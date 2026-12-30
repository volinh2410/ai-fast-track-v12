# Deploy va quan tri qua AWS SSM, khong can mo cong 22.

# --- EC2: cho SSM agent ket noi ra AWS ---
resource "aws_iam_role" "instance" {
  name = "${var.name_prefix}-instance"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRole"
      Principal = { Service = "ec2.amazonaws.com" }
    }]
  })
}

resource "aws_iam_role_policy_attachment" "instance_ssm" {
  role       = aws_iam_role.instance.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

resource "aws_iam_instance_profile" "instance" {
  name = "${var.name_prefix}-instance"
  role = aws_iam_role.instance.name
}

# --- Lenh deploy co dinh: CI chi truyen duoc commit SHA, khong chay duoc lenh tuy y ---
resource "aws_ssm_document" "deploy" {
  name            = "${var.name_prefix}-deploy"
  document_type   = "Command"
  document_format = "JSON"
  content = jsonencode({
    schemaVersion = "2.2"
    description   = "Deploy one commit of the W7 staging app."
    parameters = {
      Sha = {
        type           = "String"
        description    = "Full commit SHA."
        allowedPattern = "^[0-9a-f]{40}$"
      }
    }
    mainSteps = [{
      action = "aws:runShellScript"
      name   = "deploy"
      inputs = {
        timeoutSeconds = "900"
        runCommand = [
          "set -eu",
          "export HOME=/home/ubuntu DEPLOY_REF='{{ Sha }}' W7_IMAGE='${var.image_repository}:{{ Sha }}' W7_PUBLIC_HOST='${aws_eip.staging.public_ip}'",
          "cd /home/ubuntu/ai-fast-track-v12",
          "runuser -u ubuntu -- git fetch -q origin \"$DEPLOY_REF\"",
          "runuser -u ubuntu -- git show \"$DEPLOY_REF:practice/week07/deploy_staging.sh\" > /run/w7-deploy_staging.sh",
          "runuser -u ubuntu -- sh /run/w7-deploy_staging.sh",
        ]
      }
    }]
  })
}

# --- GitHub Actions: dang nhap AWS bang OIDC, khong luu access key ---
resource "aws_iam_openid_connect_provider" "github" {
  url            = "https://token.actions.githubusercontent.com"
  client_id_list = ["sts.amazonaws.com"]
}

resource "aws_iam_role" "github_deploy" {
  name = "${var.name_prefix}-github-deploy"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRoleWithWebIdentity"
      Principal = { Federated = aws_iam_openid_connect_provider.github.arn }
      Condition = {
        StringEquals = {
          "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com"
          "token.actions.githubusercontent.com:sub" = var.github_oidc_subjects
        }
      }
    }]
  })
}

resource "aws_iam_role_policy" "github_deploy" {
  name = "deploy-staging"
  role = aws_iam_role.github_deploy.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = "ssm:SendCommand"
        Resource = [aws_ssm_document.deploy.arn, aws_instance.staging.arn]
      },
      {
        # Hai API nay khong ho tro gioi han theo resource.
        Effect   = "Allow"
        Action   = ["ssm:GetCommandInvocation", "ec2:DescribeInstances"]
        Resource = "*"
      },
    ]
  })
}
