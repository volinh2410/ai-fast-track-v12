# W7 staging Terraform

Tao 1 EC2 Ubuntu de chay Docker Compose tuan 7. Khong tao RDS, ECS, ALB.

## Tao may

Can AWS CLI da login va Terraform.

```powershell
Copy-Item infra/terraform.tfvars.example infra/terraform.tfvars
# May moi: tam dat ssh_allowed_cidrs = ["<IP public cua ban>/32"] de copy .env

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

Copy xong thi dat lai `ssh_allowed_cidrs = []` va `terraform apply` de dong cong 22.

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

## Quan tri qua SSM

Cong 22 dong. Mo shell tren EC2 bang AWS Console: **EC2 -> Connect -> Session Manager**, hoac bang CLI (can cai Session Manager plugin):

```powershell
aws ssm start-session --region ap-southeast-1 --target <INSTANCE_ID>
```

Session vao bang user `ssm-user`. Sua `.env`: `sudo nano /home/ubuntu/ai-fast-track-v12/.env`, roi deploy lai.

Can `scp` thi tam dat `ssh_allowed_cidrs` thanh IP cua ban, apply, dung xong dat lai `[]`.

## GitHub Actions deploy

CI dang nhap AWS bang OIDC, khong luu access key. Role chi chay duoc document `w7-staging-deploy` voi mot commit SHA tren dung EC2 nay, va chi tin job dung environment `staging` cua repo nay (`github_oidc_subjects`).

Tao 2 secret:

- `AWS_DEPLOY_ROLE_ARN`: lay bang `terraform -chdir=infra output -raw github_deploy_role_arn`
- `EC2_HOST`: IP public

EC2 phai dang bat khi deploy. Neu dang tat, job bao `EC2 w7-staging is not running`; bat may roi re-run job `deploy`.

Neu gan role cho may dang chay ma SSM chua `Online`, restart agent: `sudo snap restart amazon-ssm-agent`.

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
