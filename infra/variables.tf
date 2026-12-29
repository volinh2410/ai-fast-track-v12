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
  description = "CIDR blocks allowed to SSH. Use your public IP /32."
}

variable "allow_github_actions_ssh" {
  type        = bool
  description = "Open SSH to GitHub-hosted runners so Actions can deploy. Key-only auth still required."
  default     = true
}

variable "app_port" {
  type        = number
  description = "Public FastAPI port."
  default     = 8027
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
