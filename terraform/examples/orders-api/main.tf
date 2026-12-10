# What a service team writes to get a production-ready service.
# The VPC, subnets and shared ALB come from the platform (inputs below).

terraform {
  required_version = ">= 1.6"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.75"
    }
    archive = {
      source  = "hashicorp/archive"
      version = "~> 2.4"
    }
  }
  backend "s3" {}
}

provider "aws" {
  region = "eu-central-1"

  default_tags {
    tags = {
      Service     = "orders-api"
      Environment = var.environment
      Team        = "orders"
      ManagedBy   = "terraform"
      CostCenter  = "trading"
    }
  }
}

data "aws_caller_identity" "current" {}
data "aws_region" "current" {}

locals {
  is_prod = var.environment == "production"
}

# ---- shared per-account KMS key (one key, not one per service: $1/month each) ----

data "aws_iam_policy_document" "kms" {
  statement {
    sid       = "AccountAdmin"
    actions   = ["kms:*"]
    resources = ["*"]
    principals {
      type        = "AWS"
      identifiers = ["arn:aws:iam::${data.aws_caller_identity.current.account_id}:root"]
    }
  }
  statement {
    sid       = "CloudWatchLogs"
    actions   = ["kms:Encrypt*", "kms:Decrypt*", "kms:ReEncrypt*", "kms:GenerateDataKey*", "kms:Describe*"]
    resources = ["*"]
    principals {
      type        = "Service"
      identifiers = ["logs.${data.aws_region.current.name}.amazonaws.com"]
    }
  }
}

resource "aws_kms_key" "platform" {
  description         = "Platform key: logs, ECR, secrets"
  enable_key_rotation = true
  policy              = data.aws_iam_policy_document.kms.json
}

# ---- image registry ------------------------------------------------------------------

resource "aws_ecr_repository" "orders_api" {
  name                 = "orders-api"
  image_tag_mutability = "IMMUTABLE"

  image_scanning_configuration {
    scan_on_push = true
  }

  encryption_configuration {
    encryption_type = "KMS"
    kms_key         = aws_kms_key.platform.arn
  }
}

# Storage costs grow silently: keep recent releases, drop untagged layers fast.
resource "aws_ecr_lifecycle_policy" "orders_api" {
  repository = aws_ecr_repository.orders_api.name
  policy = jsonencode({
    rules = [
      {
        rulePriority = 1
        description  = "Expire untagged images after 7 days"
        selection    = { tagStatus = "untagged", countType = "sinceImagePushed", countUnit = "days", countNumber = 7 }
        action       = { type = "expire" }
      },
      {
        rulePriority = 2
        description  = "Keep the last 30 images"
        selection    = { tagStatus = "any", countType = "imageCountMoreThan", countNumber = 30 }
        action       = { type = "expire" }
      },
    ]
  })
}

# ---- cluster ---------------------------------------------------------------------------

resource "aws_ecs_cluster" "this" {
  name = "apps-${var.environment}"

  setting {
    name  = "containerInsights"
    value = local.is_prod ? "enabled" : "disabled"
  }
}

resource "aws_ecs_cluster_capacity_providers" "this" {
  cluster_name       = aws_ecs_cluster.this.name
  capacity_providers = ["FARGATE", "FARGATE_SPOT"]
}

# ---- the service: this block is what a team actually writes -----------------------------

module "orders_api" {
  source = "../../modules/ecs-service"

  name                   = "orders-api"
  image                  = "${aws_ecr_repository.orders_api.repository_url}:${var.initial_image_tag}"
  cluster_arn            = aws_ecs_cluster.this.arn
  cluster_name           = aws_ecs_cluster.this.name
  vpc_id                 = var.vpc_id
  subnet_ids             = var.private_subnet_ids
  alb_listener_arn       = var.alb_listener_arn
  alb_security_group_id  = var.alb_security_group_id
  listener_rule_priority = 100
  path_patterns          = ["/orders*", "/health"]
  kms_key_arn            = aws_kms_key.platform.arn

  # prod: on-demand, 2+ tasks across AZs. non-prod: Spot, 1 task, off at night.
  min_count         = local.is_prod ? 2 : 1
  max_count         = local.is_prod ? 10 : 2
  use_spot          = !local.is_prod
  office_hours_only = !local.is_prod

  environment = {
    APP_VERSION = var.initial_image_tag
  }

  depends_on = [aws_ecs_cluster_capacity_providers.this]
}

# ---- nightly cleanup Lambda -----------------------------------------------------------------

data "archive_file" "taskdef_cleanup" {
  type        = "zip"
  source_file = "${path.module}/../../../services/taskdef-cleanup/handler.py"
  output_path = "${path.module}/build/taskdef-cleanup.zip"
}

data "aws_iam_policy_document" "taskdef_cleanup" {
  statement {
    actions   = ["ecs:ListTaskDefinitions", "ecs:DeregisterTaskDefinition"]
    resources = ["*"] # task definition actions are not resource-scoped
  }
}

module "taskdef_cleanup" {
  source = "../../modules/lambda-function"

  name                 = "taskdef-cleanup-${var.environment}"
  package_path         = data.archive_file.taskdef_cleanup.output_path
  package_hash         = data.archive_file.taskdef_cleanup.output_base64sha256
  handler              = "handler.handler"
  memory_mb            = 128
  timeout_seconds      = 120
  reserved_concurrency = 1
  policy_json          = data.aws_iam_policy_document.taskdef_cleanup.json
  kms_key_arn          = aws_kms_key.platform.arn

  environment = {
    FAMILIES = "orders-api"
    KEEP     = "10"
    DRY_RUN  = "true"
  }
}

resource "aws_cloudwatch_event_rule" "nightly" {
  name                = "taskdef-cleanup-${var.environment}"
  schedule_expression = "cron(0 2 * * ? *)"
}

resource "aws_cloudwatch_event_target" "nightly" {
  rule = aws_cloudwatch_event_rule.nightly.name
  arn  = module.taskdef_cleanup.alias_arn
}

resource "aws_lambda_permission" "events" {
  statement_id  = "AllowEventBridge"
  action        = "lambda:InvokeFunction"
  function_name = module.taskdef_cleanup.function_name
  qualifier     = "live"
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.nightly.arn
}

# ---- CI access ---------------------------------------------------------------------------------

module "github_deploy" {
  source = "../../modules/github-oidc"

  name               = "gha-orders-api-${var.environment}"
  create_provider    = var.create_oidc_provider
  allowed_subjects   = ["repo:${var.github_repository}:environment:${var.environment}"]
  ecr_repository_arn = aws_ecr_repository.orders_api.arn
  ecs_service_arns   = [module.orders_api.service_arn]
  pass_role_arns     = [module.orders_api.execution_role_arn, module.orders_api.task_role_arn]
}
