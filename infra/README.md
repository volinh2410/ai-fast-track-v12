# W7 staging Terraform

Tao 1 EC2 Ubuntu de chay Docker Compose tuan 7. Khong tao RDS, ECS, ALB.

## Tao may

Can AWS CLI da login va Terraform.

```powershell
Copy-Item infra/terraform.tfvars.example infra/terraform.tfvars
# Sua ssh_allowed_cidrs thanh IP public cua ban, vi du ["1.2.3.4/32"]

cd infra
terraform init
terraform apply
```

`terraform apply` se tao key `infra/w7-staging.pem` (khong commit) va in `staging_url`.

Tren Windows, neu SSH bao key permission:

```powershell
icacls infra\w7-staging.pem /inheritance:r
icacls infra\w7-staging.pem /grant:r "$($env:USERNAME):(R)"
```

Doi 1-2 phut de user data cai Docker xong, roi SSH:

```powershell
ssh -i infra/w7-staging.pem ubuntu@<PUBLIC_IP>
```

## Dua app len staging

Tren may local, copy `.env` staging len EC2. Khong commit file nay.

```powershell
scp -i infra/w7-staging.pem .env ubuntu@<PUBLIC_IP>:/home/ubuntu/ai-fast-track-v12/.env
ssh -i infra/w7-staging.pem ubuntu@<PUBLIC_IP> "cd ai-fast-track-v12 && W7_PUBLIC_HOST=<PUBLIC_IP> sh practice/week07/deploy_staging.sh"
```

`.env` tren staging can it nhat:

```env
OPENAI_API_KEY=...
OPENAI_MODEL=...
DATABASE_URL=postgresql://training:training@db:5432/aibootcamp
LOCAL_EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
JIRA_INPROCESS=1
W6_USE_LLM=0
W7_ENV=staging
W7_JWT_SECRET=doi-chuoi-ngau-nhien
W7_PM_ALPHA_PASSWORD=doi-mat-khau-alpha
W7_PM_BETA_PASSWORD=doi-mat-khau-beta
W7_PM_GAMMA_PASSWORD=doi-mat-khau-gamma
W7_LEAD_PASSWORD=doi-mat-khau-lead
W7_ALLOW_INJECT=0
W7_ENABLE_PROBE=0
```

Kiem tra: `https://<PUBLIC_IP>:8027/health/ready`.

May hien tai: `https://52.74.52.32:8027`.

## HTTPS

Caddy (`practice/week07/docker-compose.https.yml`) giu cong 8027, tu xin va gia han chung chi Let's Encrypt cho IP. Chung chi chi co han khoang 6 ngay nen cong 80 phai luon mo. `W7_CORS_ORIGINS` duoc file Compose nay dat, khong can khai bao trong `.env`.

May da tao truoc khi co HTTPS: mo cong 80 truoc khi deploy, chi apply Security Group:

```powershell
cd infra
terraform plan "-target=aws_security_group.staging"
terraform apply "-target=aws_security_group.staging"
```

Plan phai la `0 to add, 1 to change, 0 to destroy`. AMI da khoa bang `ignore_changes`, nen Ubuntu ra ban moi khong lam Terraform tao lai EC2. Sua `user_data.sh` van tao lai may va mat `.env` + du lieu, nen luon doc plan truoc khi apply. Muon doi sang AMI moi: `terraform apply "-replace=aws_instance.staging"`.

Khong dung `sudo w7-up` nua, vi lenh do chi chay ban HTTP va trung cong 8027 voi Caddy.

## GitHub Actions deploy

Mo SSH cho runner: `allow_github_actions_ssh = true` (mac dinh). Auth van dung key.

Tao secret `EC2_HOST`, `EC2_USER`, `EC2_SSH_KEY`, `EC2_KNOWN_HOSTS`.

`EC2_KNOWN_HOSTS` cua may hien tai:

```
52.74.52.32 ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIHKq3aEATVXJY2Rm/jqm1vM+qc6rPhdaRw5ApIj0GhA7
52.74.52.32 ssh-rsa AAAAB3NzaC1yc2EAAAADAQABAAABgQC/HRjdY/+96w6s7d23SFI4533k0ROluNl4PjiIW977amVN7mjwmboXr6bVyTE/eYPI9iGhtCt1VEk6dArf76/X3FwffbiKT4gEqVoZZcEC54nRhXsyQ2gPh44BCUl31NjXqoCiTOcUoEaZfbWTYo21DVplcJnpnqO7/u+ejRUStWMfW/cK1zXCIewHGE2WxXdDWtIxBrtaQaXu1uXkoWeXruCjO144Gr+oAZZsRnXM1rUQWLvem4LJpe8Y9a6tCcMPC4kOEAjV4ooKjV+ELyCiEHij7pYbY0vJmsKuDEJhs/hzjdVzV0vY6AwNJF2/NJBA94mPWDmICg0UULP/wCM0SWpky5qu6R7zxoF7z5ash5RrERYCEMYOV+y7TsrL4EQjIYewcWWTh1/8C6+eIxOkxcCUU1Mu9mB28KEFNoFs90WXOD13bnRgyZxC4F5rAuYDMvpMd/brvRZxteL2wTLwI5jxXVzFwXn5/xn+Nm1+tTr+hy8DEv0L9eCZ3YkVvv8=
52.74.52.32 ecdsa-sha2-nistp256 AAAAE2VjZHNhLXNoYTItbmlzdHAyNTYAAAAIbmlzdHAyNTYAAABBBK/nZeOCUuKmlZzqFBAFx32n0WYjxNSzzKVnIls9Z7TVacck5pO2EJsSzFeOeBachxxi/amtvJ3VEMtD9oSAqRY=
```

Neu `terraform destroy` roi tao may moi, lay lai host key. `ssh-keyscan` tren Windows may nay bi loi KEX.

Push `week07` hoac **Run workflow** se deploy sau khi job `harden` xanh.

## Tat may / xoa ha tang

Stop de het phi gio EC2, disk van con:

```powershell
aws ec2 stop-instances --instance-ids <INSTANCE_ID>
```

Xoa het staging:

```powershell
cd infra
terraform destroy
```

Mac dinh `t3.small` + swap 2 GB. Neu ingest bi OOM, doi `instance_type = "t3.medium"` roi `terraform apply`.
