output "bucket" {
  description = "Bucket com o código da aplicação"
  value       = aws_s3_bucket.app.id
}

output "instance_public_dns" {
  description = "DNS público da EC2"
  value       = aws_instance.api.public_dns
}

output "api_url" {
  description = "Endereço da página da API (aguarde de 3 a 5 minutos após o apply)"
  value       = "http://${aws_instance.api.public_dns}:5000"
}
