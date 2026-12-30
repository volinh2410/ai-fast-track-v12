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

output "ssh_command" {
  value = "ssh -i infra/${var.name_prefix}.pem ubuntu@${aws_eip.staging.public_ip}"
}

output "private_key_path" {
  value = local_sensitive_file.private_key.filename
}
