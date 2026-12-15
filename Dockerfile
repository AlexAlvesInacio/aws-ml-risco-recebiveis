# Imagem de ferramentas: Terraform e AWS CLI sempre nas versões mais recentes.
# Funciona em Intel/AMD (amd64) e em Apple Silicon/ARM (arm64), detectando a arquitetura.
FROM ubuntu:latest

RUN apt-get update && \
    apt-get install -y --no-install-recommends ca-certificates curl unzip jq less groff && \
    rm -rf /var/lib/apt/lists/*

# Terraform: descobre a última versão pela API oficial da HashiCorp
RUN ARQ=$(dpkg --print-architecture) && \
    VERSAO=$(curl -fsSL https://api.releases.hashicorp.com/v1/releases/terraform/latest | jq -r .version) && \
    curl -fsSLo /tmp/terraform.zip https://releases.hashicorp.com/terraform/${VERSAO}/terraform_${VERSAO}_linux_${ARQ}.zip && \
    unzip /tmp/terraform.zip -d /usr/local/bin && \
    rm /tmp/terraform.zip

# AWS CLI v2: o pacote "latest" da AWS já é sempre a última versão
RUN case "$(uname -m)" in aarch64) ARQ=aarch64 ;; *) ARQ=x86_64 ;; esac && \
    curl -fsSLo /tmp/awscli.zip https://awscli.amazonaws.com/awscli-exe-linux-${ARQ}.zip && \
    unzip -q /tmp/awscli.zip -d /tmp && \
    /tmp/aws/install && \
    rm -rf /tmp/aws /tmp/awscli.zip

WORKDIR /projeto/iac

CMD ["/bin/bash"]
