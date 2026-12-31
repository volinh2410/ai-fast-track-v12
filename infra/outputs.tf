output "instance_id" {
  value = aws_instance.staging.id
}

output "public_ip" {
  value = aws_eip.staging.public_ip
}

output "staging_url" {
  value = "https://${aws_eip.staging.public_ip}:${var.app_port}"
}

output "health_url" {
  value = "https://${aws_eip.staging.public_ip}:${var.app_port}/health/ready"
}

output "shell_command" {
  value = "aws ssm start-session --region ${var.aws_region} --target ${aws_instance.staging.id}"
}

output "github_deploy_role_arn" {
  description = "Value for the GitHub secret AWS_DEPLOY_ROLE_ARN."
  value       = aws_iam_role.github_deploy.arn
}

output "private_key_path" {
  value = local_sensitive_file.private_key.filename
}
