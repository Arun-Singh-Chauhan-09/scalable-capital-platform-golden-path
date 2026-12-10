variable "environment" {
  type = string
  validation {
    condition     = contains(["staging", "production"], var.environment)
    error_message = "environment must be staging or production."
  }
}

variable "github_repository" {
  description = "OWNER/REPO allowed to deploy."
  type        = string
  default     = "Arun-Singh-Chauhan-09/scalable-capital-platform-golden-path"
}

variable "create_oidc_provider" {
  type    = bool
  default = true
}

variable "initial_image_tag" {
  description = "Tag for the first apply only; CI deploys every later version."
  type        = string
  default     = "bootstrap"
}

variable "vpc_id" {
  type = string
}

variable "private_subnet_ids" {
  type = list(string)
}

variable "alb_listener_arn" {
  type = string
}

variable "alb_security_group_id" {
  type = string
}

output "deploy_role_arn" {
  description = "Set as the GitHub environment variable AWS_DEPLOY_ROLE_ARN."
  value       = module.github_deploy.role_arn
}

output "ecr_repository" {
  value = aws_ecr_repository.orders_api.name
}

output "ecs_cluster" {
  value = aws_ecs_cluster.this.name
}

output "ecs_service" {
  value = module.orders_api.service_name
}
