output "instance_id" {
  value = aws_instance.node.id
}

output "public_ip" {
  description = "Create app and Jenkins A records pointing here after deployment approval."
  value       = aws_eip.node.public_ip
}

output "ami_id" {
  description = "Record this reviewed AMI in configuration before deployment."
  value       = aws_instance.node.ami
}

output "ssm_command" {
  value = "aws ssm start-session --region ${var.aws_region} --target ${aws_instance.node.id}"
}

output "planned_hostnames" {
  value = { application = var.app_hostname, jenkins = var.jenkins_hostname }
}
