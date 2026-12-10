# A Lambda function with the platform defaults:
#   ARM64 (cheaper per GB-second), bounded log retention, encrypted logs,
#   X-Ray tracing, published versions behind a `live` alias (deploys and
#   rollbacks move the alias), optional concurrency cap so a bug can't run up a bill.

terraform {
  required_version = ">= 1.6"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.40, < 6.0"
    }
  }
}

variable "name" {
  type = string
}

variable "package_path" {
  description = "Zip built by CI (or archive_file in the caller)."
  type        = string
}

variable "package_hash" {
  description = "base64 sha256 of the zip, so Terraform only updates code that changed."
  type        = string
}

variable "handler" {
  type = string
}

variable "runtime" {
  type    = string
  default = "python3.12"
}

variable "memory_mb" {
  description = "Measure before raising: more memory is also more CPU, and more cost."
  type        = number
  default     = 256
}

variable "timeout_seconds" {
  type    = number
  default = 30
}

variable "reserved_concurrency" {
  description = "Hard cap on parallel executions; -1 = no cap."
  type        = number
  default     = 5
}

variable "environment" {
  type    = map(string)
  default = {}
}

variable "policy_json" {
  description = "What the function may call. Null = logs only."
  type        = string
  default     = null
}

variable "kms_key_arn" {
  type = string
}

variable "log_retention_days" {
  type    = number
  default = 30
}

data "aws_iam_policy_document" "assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "this" {
  name_prefix        = "${substr(var.name, 0, 24)}-"
  assume_role_policy = data.aws_iam_policy_document.assume.json
}

resource "aws_iam_role_policy_attachment" "basic" {
  role       = aws_iam_role.this.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

resource "aws_iam_role_policy_attachment" "xray" {
  role       = aws_iam_role.this.name
  policy_arn = "arn:aws:iam::aws:policy/AWSXRayDaemonWriteAccess"
}

resource "aws_iam_role_policy" "extra" {
  count  = var.policy_json == null ? 0 : 1
  role   = aws_iam_role.this.id
  policy = var.policy_json
}

resource "aws_cloudwatch_log_group" "this" {
  name              = "/aws/lambda/${var.name}"
  retention_in_days = var.log_retention_days
  kms_key_id        = var.kms_key_arn
}

resource "aws_lambda_function" "this" {
  function_name                  = var.name
  role                           = aws_iam_role.this.arn
  filename                       = var.package_path
  source_code_hash               = var.package_hash
  handler                        = var.handler
  runtime                        = var.runtime
  architectures                  = ["arm64"]
  memory_size                    = var.memory_mb
  timeout                        = var.timeout_seconds
  reserved_concurrent_executions = var.reserved_concurrency
  publish                        = true

  tracing_config {
    mode = "Active"
  }

  environment {
    variables = merge({ POWERTOOLS_SERVICE_NAME = var.name }, var.environment)
  }

  depends_on = [aws_cloudwatch_log_group.this, aws_iam_role_policy_attachment.basic]
}

resource "aws_lambda_alias" "live" {
  name             = "live"
  function_name    = aws_lambda_function.this.function_name
  function_version = aws_lambda_function.this.version
}

output "function_name" {
  value = aws_lambda_function.this.function_name
}

output "alias_arn" {
  description = "Invoke the alias, not $LATEST."
  value       = aws_lambda_alias.live.arn
}

output "role_name" {
  value = aws_iam_role.this.name
}
