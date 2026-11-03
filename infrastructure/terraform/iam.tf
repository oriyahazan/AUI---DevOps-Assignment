data "aws_iam_policy_document" "ec2_trust" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["ec2.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "node" {
  name_prefix        = "${var.project_name}-node-"
  assume_role_policy = data.aws_iam_policy_document.ec2_trust.json
}

# Modern SSM Agent uses ssmmessages; no application AWS permissions or S3 access.
data "aws_iam_policy_document" "ssm" {
  statement {
    actions   = ["ssm:UpdateInstanceInformation"]
    resources = ["*"]
  }
  statement {
    actions = [
      "ssmmessages:CreateControlChannel", "ssmmessages:CreateDataChannel",
      "ssmmessages:OpenControlChannel", "ssmmessages:OpenDataChannel"
    ]
    resources = ["*"]
  }
}

resource "aws_iam_role_policy" "ssm" {
  name   = "session-manager"
  role   = aws_iam_role.node.id
  policy = data.aws_iam_policy_document.ssm.json
}

resource "aws_iam_instance_profile" "node" {
  name_prefix = "${var.project_name}-"
  role        = aws_iam_role.node.name
}
