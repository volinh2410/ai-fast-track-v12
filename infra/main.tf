data "aws_vpc" "default" {
  default = true
}

data "aws_subnet" "public" {
  vpc_id            = data.aws_vpc.default.id
  availability_zone = var.availability_zone
  default_for_az    = true
}

data "aws_ami" "ubuntu" {
  most_recent = true
  owners      = ["099720109477"]

  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd-gp3/ubuntu-noble-24.04-amd64-server-*"]
  }

  filter {
    name   = "virtualization-type"
    values = ["hvm"]
  }
}

resource "tls_private_key" "staging" {
  algorithm = "RSA"
  rsa_bits  = 4096
}

resource "aws_key_pair" "staging" {
  key_name   = "${var.name_prefix}-key"
  public_key = tls_private_key.staging.public_key_openssh
}

resource "local_sensitive_file" "private_key" {
  filename        = "${path.module}/${var.name_prefix}.pem"
  content         = tls_private_key.staging.private_key_pem
  file_permission = "0600"
}

resource "aws_security_group" "staging" {
  name        = "${var.name_prefix}-sg"
  description = "W7 staging: SSH from allowlist, API on app port."
  vpc_id      = data.aws_vpc.default.id

  # Mac dinh khong mo cong 22; quan tri va deploy qua SSM.
  dynamic "ingress" {
    for_each = length(var.ssh_allowed_cidrs) > 0 ? [1] : []
    content {
      description = "SSH"
      from_port   = 22
      to_port     = 22
      protocol    = "tcp"
      cidr_blocks = var.ssh_allowed_cidrs
    }
  }

  ingress {
    description = "Week 7 API"
    from_port   = var.app_port
    to_port     = var.app_port
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  ingress {
    description = "ACME HTTP-01 for the HTTPS certificate"
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = {
    Name = "${var.name_prefix}-sg"
  }
}

resource "aws_instance" "staging" {
  ami                         = data.aws_ami.ubuntu.id
  instance_type               = var.instance_type
  subnet_id                   = data.aws_subnet.public.id
  vpc_security_group_ids      = [aws_security_group.staging.id]
  key_name                    = aws_key_pair.staging.key_name
  associate_public_ip_address = true
  iam_instance_profile        = aws_iam_instance_profile.instance.name
  user_data = templatefile("${path.module}/user_data.sh", {
    repo_url    = var.repo_url
    repo_branch = var.repo_branch
  })
  user_data_replace_on_change = true

  # Khoa AMI: Ubuntu ra ban moi thi khong tao lai may (mat .env va du lieu Postgres).
  lifecycle {
    ignore_changes = [ami]
  }

  metadata_options {
    http_tokens = "required"
    # 1 hop: container khong lay duoc quyen cua IAM role gan vao may.
    http_put_response_hop_limit = 1
  }

  root_block_device {
    volume_type           = "gp3"
    volume_size           = var.root_volume_gb
    delete_on_termination = true
  }

  tags = {
    Name = var.name_prefix
  }
}

resource "aws_eip" "staging" {
  domain = "vpc"

  tags = {
    Name = "${var.name_prefix}-eip"
  }
}

resource "aws_eip_association" "staging" {
  instance_id   = aws_instance.staging.id
  allocation_id = aws_eip.staging.id
}
