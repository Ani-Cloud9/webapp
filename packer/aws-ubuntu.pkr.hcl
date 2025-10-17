packer {
  required_plugins {
    amazon = {
      version = ">= 1.2.8"
      source  = "github.com/hashicorp/amazon"
    }
  }
}

variable "aws_region" {
  type        = string
  default     = env("AWS_REGION") != "" ? env("AWS_REGION") : "us-east-1"
  description = "AWS region to build AMI in"
}

variable "ssh_username" {
  type    = string
  default = "ubuntu"
}

variable "subnet_id" {
  type        = string
  default     = ""
  description = "Subnet ID for Packer to use (optional, uses default VPC if empty)"
}

variable "ami_users" {
  type        = list(string)
  default     = []
  description = "List of AWS account IDs to share the AMI with"
}

variable "instance_type" {
  type    = string
  default = "t2.micro"
}

# Data source to automatically find the latest Ubuntu 24.04 LTS AMI
data "amazon-ami" "ubuntu" {
  filters = {
    name                = "ubuntu/images/hvm-ssd*/ubuntu-noble-24.04-amd64-server-*"
    root-device-type    = "ebs"
    virtualization-type = "hvm"
  }
  most_recent = true
  owners      = ["099720109477"] # Canonical's official AWS account
  region      = var.aws_region
}

source "amazon-ebs" "ubuntu" {
  region          = var.aws_region
  ami_name        = "csye6225_${formatdate("YYYY_MM_DD_hh_mm_ss", timestamp())}"
  ami_description = "Ubuntu 24.04 LTS AMI for CSYE6225 webapp"
  instance_type   = var.instance_type
  source_ami      = data.amazon-ami.ubuntu.id # Dynamic AMI lookup!
  ssh_username    = var.ssh_username
  ami_users       = var.ami_users

  launch_block_device_mappings {
    device_name           = "/dev/sda1"
    volume_size           = 25
    volume_type           = "gp2"
    delete_on_termination = true
  }

  tags = {
    Name        = "csye6225-webapp-ami"
    Environment = "production"
    Project     = "CSYE6225"
    BuildDate   = timestamp()
    SourceAMI   = data.amazon-ami.ubuntu.id
  }
}

build {
  sources = ["source.amazon-ebs.ubuntu"]

  # Update system packages
  provisioner "shell" {
    environment_vars = [
    "PACKER_BUILD=true"
    ]
    inline = [
      "sudo apt-get update",
      "sudo apt-get upgrade -y -o Dpkg::Options::='--force-confdef' -o Dpkg::Options::='--force-confold'"
    ]
  }

  # Copy application artifact
  provisioner "file" {
    source      = "../app.zip"
    destination = "/tmp/app.zip"
  }

  # Copy setup script
  provisioner "file" {
    source      = "../scripts/setup.sh"
    destination = "/tmp/setup.sh"
  }

  # Run setup script
  provisioner "shell" {
    inline = [
      "sudo chmod +x /tmp/setup.sh",
      "sudo APP_SOURCE=/tmp/app.zip /tmp/setup.sh"
    ]
  }

  # Cleanup
  provisioner "shell" {
    inline = [
      "sudo rm -f /tmp/app.zip /tmp/setup.sh",
      "sudo apt-get clean"
    ]
  }
}