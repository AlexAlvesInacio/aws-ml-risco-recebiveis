# ---------------------------------------------------------------------------
# Dados auxiliares
# ---------------------------------------------------------------------------
data "aws_caller_identity" "atual" {}

# AMI mais recente do Amazon Linux 2023, sempre atualizada pela AWS
data "aws_ssm_parameter" "al2023" {
  name = "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64"
}

locals {
  nome_bucket = "${var.projeto}-${data.aws_caller_identity.atual.account_id}"
  pasta_app   = "${path.module}/../aplicacao"
  # Envia só o código-fonte; dados e modelo são gerados na própria EC2
  arquivos_app = [
    for f in fileset(local.pasta_app, "**") : f
    if !startswith(f, "dados/") && !startswith(f, "modelo/") &&
    !startswith(f, ".venv/") && !strcontains(f, "__pycache__")
  ]
}

# ---------------------------------------------------------------------------
# Bucket S3 com o código da aplicação
# ---------------------------------------------------------------------------
resource "aws_s3_bucket" "app" {
  bucket        = local.nome_bucket
  force_destroy = true
}

resource "aws_s3_bucket_public_access_block" "app" {
  bucket                  = aws_s3_bucket.app.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_object" "arquivos" {
  for_each = toset(local.arquivos_app)

  bucket = aws_s3_bucket.app.id
  key    = "aplicacao/${each.value}"
  source = "${local.pasta_app}/${each.value}"
  etag   = filemd5("${local.pasta_app}/${each.value}")
}

# ---------------------------------------------------------------------------
# Permissões da EC2: ler o bucket e ser acessada pelo Session Manager (sem SSH)
# ---------------------------------------------------------------------------
resource "aws_iam_role" "ec2" {
  name = "${var.projeto}-ec2-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action    = "sts:AssumeRole"
      Effect    = "Allow"
      Principal = { Service = "ec2.amazonaws.com" }
    }]
  })
}

resource "aws_iam_role_policy" "leitura_s3" {
  name = "${var.projeto}-leitura-s3"
  role = aws_iam_role.ec2.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action   = ["s3:GetObject", "s3:ListBucket"]
      Effect   = "Allow"
      Resource = [aws_s3_bucket.app.arn, "${aws_s3_bucket.app.arn}/*"]
    }]
  })
}

resource "aws_iam_role_policy_attachment" "ssm" {
  role       = aws_iam_role.ec2.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

resource "aws_iam_instance_profile" "ec2" {
  name = "${var.projeto}-ec2-profile"
  role = aws_iam_role.ec2.name
}

# ---------------------------------------------------------------------------
# Rede: apenas a porta 5000 aberta para entrada
# ---------------------------------------------------------------------------
resource "aws_security_group" "api" {
  name        = "${var.projeto}-sg"
  description = "Acesso HTTP a API de risco na porta 5000"

  ingress {
    description = "API Flask"
    from_port   = 5000
    to_port     = 5000
    protocol    = "tcp"
    cidr_blocks = [var.cidr_liberado]
  }

  egress {
    description = "Saida liberada"
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

# ---------------------------------------------------------------------------
# Instância EC2 que treina o modelo e sobe a API
# ---------------------------------------------------------------------------
resource "aws_instance" "api" {
  ami                    = data.aws_ssm_parameter.al2023.value
  instance_type          = var.tipo_instancia
  iam_instance_profile   = aws_iam_instance_profile.ec2.name
  vpc_security_group_ids = [aws_security_group.api.id]

  metadata_options {
    http_tokens = "required"
  }

  user_data = templatefile("${path.module}/user_data.sh.tftpl", {
    bucket = aws_s3_bucket.app.id
  })
  user_data_replace_on_change = true

  tags = {
    Name = "${var.projeto}-api"
  }

  depends_on = [aws_s3_object.arquivos, aws_iam_role_policy.leitura_s3]
}
