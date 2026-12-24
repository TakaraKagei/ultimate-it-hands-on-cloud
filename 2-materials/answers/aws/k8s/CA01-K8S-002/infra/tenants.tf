# テナントの一覧（tenants.yml）から、テナントごとのバケット・ロール・Pod Identity の関連付けを作る
locals {
  tenants = { for t in yamldecode(file("${path.module}/../../data/tenants.yml")).tenants : t.id => t }
}

module "tenant" {
  source   = "./modules/tenant"
  for_each = local.tenants

  id           = each.key
  suffix       = var.suffix
  cluster_name = aws_eks_cluster.main.name
  shifts_file  = "${path.module}/../../data/shifts/${each.key}.json"
}

output "cluster_name" {
  value = aws_eks_cluster.main.name
}

output "repository_url" {
  value = aws_ecr_repository.api.repository_url
}

output "public_subnet_cidrs" {
  value = aws_subnet.public[*].cidr_block
}

output "buckets" {
  value = { for k, m in module.tenant : k => m.bucket }
}
