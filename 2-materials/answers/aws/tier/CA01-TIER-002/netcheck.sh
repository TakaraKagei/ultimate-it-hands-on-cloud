#!/bin/bash
# 3層のネットワークが、設計どおりにできているかを確かめる
#   使い方：VPC_NAME=uitho-maruyama bash netcheck.sh
# サブネットの名前に -public- ・ -app- ・ -db- が入っていることを前提にする
set -u
: "${VPC_NAME:?VPC_NAME を指定してください}"
REGION=${AWS_REGION:-ap-northeast-1}
fail=0
ok()  { echo "OK   $1"; }
ng()  { echo "NG   $1"; fail=1; }
q()   { aws ec2 "$@" --region "$REGION" --output text; }

VPC=$(q describe-vpcs --filters "Name=tag:Name,Values=$VPC_NAME" --query 'Vpcs[0].VpcId')
[ "$VPC" = "None" ] && { echo "VPC $VPC_NAME が見つかりません"; exit 1; }

for tier in public app db; do
  azs=$(q describe-subnets --filters "Name=vpc-id,Values=$VPC" "Name=tag:Name,Values=*-$tier-*" \
        --query 'Subnets[].AvailabilityZone' | tr '\t' '\n' | sort -u | grep -c .)
  [ "$azs" -ge 2 ] && ok "$tier のサブネットが $azs つのゾーンにある" || ng "$tier のサブネットが2つ以上のゾーンにない（$azs）"
done

# サブネットごとに、関連付けられたルートテーブルの 0.0.0.0/0 の行き先を調べる
target_of() {
  local rt
  rt=$(q describe-route-tables --filters "Name=association.subnet-id,Values=$1" --query 'RouteTables[0].RouteTableId')
  [ "$rt" = "None" ] && rt=$(q describe-route-tables --filters "Name=vpc-id,Values=$VPC" "Name=association.main,Values=true" --query 'RouteTables[0].RouteTableId')
  q describe-route-tables --route-table-ids "$rt" \
    --query "RouteTables[0].Routes[?DestinationCidrBlock=='0.0.0.0/0'].[GatewayId,NatGatewayId] | [0]" | tr '\t' ' '
}

for s in $(q describe-subnets --filters "Name=vpc-id,Values=$VPC" "Name=tag:Name,Values=*-public-*" --query 'Subnets[].SubnetId'); do
  case "$(target_of "$s")" in igw-*) ok "公開サブネット $s は、インターネットゲートウェイへ出る";; *) ng "公開サブネット $s に、インターネットゲートウェイへの道がない";; esac
done
for s in $(q describe-subnets --filters "Name=vpc-id,Values=$VPC" "Name=tag:Name,Values=*-app-*" --query 'Subnets[].SubnetId'); do
  case "$(target_of "$s")" in igw-*) ng "アプリのサブネット $s が、インターネットゲートウェイに直接つながっている";; *) ok "アプリのサブネット $s は、インターネットから直接入れない";; esac
done
for s in $(q describe-subnets --filters "Name=vpc-id,Values=$VPC" "Name=tag:Name,Values=*-db-*" --query 'Subnets[].SubnetId'); do
  t=$(target_of "$s")
  [ -z "$t" ] || [ "$t" = "None" ] || [ "$t" = "None None" ] && ok "データベースのサブネット $s に、外への道がない" || ng "データベースのサブネット $s に、外への道がある（$t）"
done

auto_ip=$(q describe-subnets --filters "Name=vpc-id,Values=$VPC" "Name=tag:Name,Values=*-app-*,*-db-*" --query 'Subnets[?MapPublicIpOnLaunch==`true`].SubnetId')
[ -z "$auto_ip" ] && ok "アプリとデータベースのサブネットは、パブリック IP を自動で付けない" || ng "パブリック IP を自動で付けるサブネットがある：$auto_ip"

sg() { q describe-security-groups --filters "Name=vpc-id,Values=$VPC" "Name=group-name,Values=$VPC_NAME-$1" --query 'SecurityGroups[0].GroupId'; }
DB_SG=$(sg db); APP_SG=$(sg app)
cidr_rules=$(q describe-security-group-rules --filters "Name=group-id,Values=$DB_SG" --query 'SecurityGroupRules[?IsEgress==`false` && CidrIpv4!=null].CidrIpv4')
[ -z "$cidr_rules" ] && ok "データベースのセキュリティグループは、IP の範囲ではなくグループで許可している" || ng "データベースに、IP の範囲での許可がある：$cidr_rules"
ssh=$(q describe-security-group-rules --filters "Name=group-id,Values=$APP_SG" --query 'SecurityGroupRules[?IsEgress==`false` && FromPort<=`22` && ToPort>=`22`].SecurityGroupRuleId')
[ -z "$ssh" ] && ok "アプリのセキュリティグループで、22番（SSH）を開けていない" || ng "アプリで22番が開いている"

exit $fail
