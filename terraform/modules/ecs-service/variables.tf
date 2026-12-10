variable "name" {
  description = "Service name; also the container name and task family."
  type        = string
  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,30}$", var.name))
    error_message = "name: lowercase letters, digits and dashes, 3-31 characters."
  }
}

variable "image" {
  description = "Initial image. Prefer a digest (…@sha256:…); CI deploys later revisions."
  type        = string
}

variable "cluster_arn" {
  type = string
}

variable "cluster_name" {
  type = string
}

variable "vpc_id" {
  type = string
}

variable "subnet_ids" {
  description = "Private subnets. Tasks never get a public IP."
  type        = list(string)
}

variable "alb_listener_arn" {
  type = string
}

variable "alb_security_group_id" {
  type = string
}

variable "listener_rule_priority" {
  type = number
}

variable "path_patterns" {
  type    = list(string)
  default = ["/*"]
}

variable "container_port" {
  type    = number
  default = 8080
}

variable "health_check_path" {
  type    = string
  default = "/health"
}

variable "cpu" {
  description = "Fargate CPU units. Start small; scale out, not up."
  type        = number
  default     = 256
  validation {
    condition     = contains([256, 512, 1024, 2048, 4096], var.cpu)
    error_message = "cpu must be a Fargate size: 256, 512, 1024, 2048 or 4096."
  }
}

variable "memory" {
  type    = number
  default = 512
}

variable "cpu_architecture" {
  description = "ARM64 (Graviton) is the default: same work for less money."
  type        = string
  default     = "ARM64"
  validation {
    condition     = contains(["ARM64", "X86_64"], var.cpu_architecture)
    error_message = "cpu_architecture must be ARM64 or X86_64."
  }
}

variable "min_count" {
  type    = number
  default = 2
}

variable "max_count" {
  type    = number
  default = 6
  validation {
    condition     = var.max_count >= 1 && var.max_count <= 50
    error_message = "max_count must be 1-50; ask the platform team for more."
  }
}

variable "cpu_target_percent" {
  type    = number
  default = 60
}

variable "use_spot" {
  description = "Run most tasks on Fargate Spot (one on-demand task stays as a base). Good for non-prod."
  type        = bool
  default     = false
}

variable "spot_weight" {
  type    = number
  default = 3
}

variable "office_hours_only" {
  description = "Scale to zero 20:00-07:00 and at weekends (Europe/Berlin). Non-prod only."
  type        = bool
  default     = false
}

variable "environment" {
  description = "Plain, non-secret configuration."
  type        = map(string)
  default     = {}
}

variable "secrets" {
  description = "Env var name -> Secrets Manager or SSM parameter ARN."
  type        = map(string)
  default     = {}
}

variable "task_policy_json" {
  description = "IAM policy for the application itself. Null = no AWS permissions."
  type        = string
  default     = null
}

variable "kms_key_arn" {
  description = "Shared platform KMS key for logs and secrets (one key per account, not per service)."
  type        = string
}

variable "log_retention_days" {
  type    = number
  default = 30
  validation {
    condition     = contains([7, 14, 30, 60, 90, 180, 365], var.log_retention_days)
    error_message = "Pick a standard retention; logs that never expire are a slow cost leak."
  }
}
