variable "regiao" {
  description = "Região da AWS onde os recursos serão criados."
  type        = string
  default     = "us-east-2"
}

variable "projeto" {
  description = "Prefixo usado no nome dos recursos."
  type        = string
  default     = "risco-recebiveis"
}

variable "tipo_instancia" {
  description = "Tipo da instância EC2 que executa a API."
  type        = string
  default     = "t3.micro"
}

variable "cidr_liberado" {
  description = "Faixa de IPs que pode acessar a API na porta 5000. Troque pelo seu IP com /32 para restringir."
  type        = string
  default     = "0.0.0.0/0"
}
