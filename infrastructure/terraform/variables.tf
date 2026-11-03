variable "aws_region" {
  description = "AWS deployment region."
  type        = string
  default     = "il-central-1"
}

variable "aws_account_id" {
  description = "Expected AWS account; prevents accidental deployment to another account."
  type        = string
  validation {
    condition     = can(regex("^[0-9]{12}$", var.aws_account_id))
    error_message = "Supply a 12-digit AWS account ID."
  }
}

variable "project_name" {
  type    = string
  default = "aui-devops"
  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,30}$", var.project_name))
    error_message = "Use 3–31 lowercase letters, digits, or hyphens, starting with a letter."
  }
}

variable "instance_type" {
  description = "2 vCPU / 4 GiB starting point; run Jenkins builds serially and monitor memory."
  type        = string
  default     = "t3.medium"
  validation {
    condition     = can(regex("^t3(a)?\\.", var.instance_type))
    error_message = "Use an x86 T3 or T3a instance; the AMI and CPU credit configuration target these families."
  }
}

variable "k3s_version" {
  description = "Explicit reviewed K3s release, for example vX.Y.Z+k3sN. No floating latest version."
  type        = string
  validation {
    condition     = can(regex("^v[0-9]+\\.[0-9]+\\.[0-9]+\\+k3s[0-9]+$", var.k3s_version))
    error_message = "Supply an exact K3s release in vX.Y.Z+k3sN format."
  }
}

variable "ami_id" {
  description = "Optional reviewed Ubuntu 24.04 amd64 AMI in the selected region. Null discovers Canonical's latest. Pin before apply."
  type        = string
  default     = null
  nullable    = true
}

variable "app_hostname" {
  description = "Future app DNS name; null until a domain is available. Does not create DNS or TLS resources."
  type        = string
  default     = null
  validation {
    condition     = var.app_hostname == null ? true : can(regex("^([a-z0-9]([a-z0-9-]*[a-z0-9])?\\.)+[a-z]{2,}$", var.app_hostname))
    error_message = "Use a lowercase DNS hostname, without a scheme or path."
  }
}

variable "jenkins_hostname" {
  description = "Future Jenkins DNS name; null until a domain is available."
  type        = string
  default     = null
  validation {
    condition     = var.jenkins_hostname == null ? true : can(regex("^([a-z0-9]([a-z0-9-]*[a-z0-9])?\\.)+[a-z]{2,}$", var.jenkins_hostname))
    error_message = "Use a lowercase DNS hostname, without a scheme or path."
  }
}
