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
ssh -i infra/w7-staging.pem ubuntu@<PUBLIC_IP> "sudo w7-up"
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
W7_CORS_ORIGINS=http://<PUBLIC_IP>:8027
```

Kiem tra: `http://<PUBLIC_IP>:8027/health/ready`.

May hien tai: `http://52.74.52.32:8027`.

## GitHub Actions deploy

Mo SSH cho runner: `allow_github_actions_ssh = true` (mac dinh). Auth van dung key.

Tao 3 secret `EC2_HOST`, `EC2_USER`, `EC2_SSH_KEY`. Push `week07` se deploy sau khi job `harden` xanh.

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
