variable "aws_region" {
  type        = string
  description = "AWS region for the staging EC2."
  default     = "ap-southeast-1"
}

variable "availability_zone" {
  type        = string
  description = "AZ of the default public subnet."
  default     = "ap-southeast-1a"
}

variable "name_prefix" {
  type        = string
  description = "Prefix for staging resource names."
  default     = "w7-staging"
}

variable "instance_type" {
  type        = string
  description = "EC2 size. t3.small is the cost default; raise to t3.medium if ingest OOMs."
  default     = "t3.small"
}

variable "root_volume_gb" {
  type        = number
  description = "Root EBS volume size in GiB."
  default     = 20
}

variable "ssh_allowed_cidrs" {
  type        = list(string)
  description = "CIDR blocks allowed to SSH. Empty keeps port 22 closed; set your public IP /32 only while you need it."
  default     = []
}

variable "app_port" {
  type        = number
  description = "Public FastAPI port."
  default     = 8027
}

variable "image_repository" {
  type        = string
  description = "GHCR image CI pushes, without tag."
  default     = "ghcr.io/volinh2410/ai-fast-track-v12/week07"
}

variable "github_oidc_subjects" {
  type        = list(string)
  description = "GitHub OIDC sub claims allowed to deploy. Repo and owner IDs are part of the claim."
  default     = ["repo:volinh2410@43195761/ai-fast-track-v12@1456415775:environment:staging"]
}

variable "repo_url" {
  type        = string
  description = "Git repo cloned onto the instance."
  default     = "https://github.com/volinh2410/ai-fast-track-v12.git"
}

variable "repo_branch" {
  type        = string
  description = "Branch checked out on first boot."
  default     = "week07"
}
