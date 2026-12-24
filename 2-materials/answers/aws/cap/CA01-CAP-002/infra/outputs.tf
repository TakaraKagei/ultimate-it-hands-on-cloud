output "api_url" {
  value = aws_apigatewayv2_stage.default.invoke_url
}

output "table" {
  value = aws_dynamodb_table.main.name
}

output "function" {
  value = aws_lambda_function.app.function_name
}

output "alarm_topic" {
  value = aws_sns_topic.alarm.arn
}
