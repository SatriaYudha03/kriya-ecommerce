variable "proxmox_endpoint" {
  description = "URL Proxmox (hanya terjangkau lewat OpenVPN)"
  type        = string
  default     = "https://192.168.4.2:8006/"
}

variable "proxmox_api_token" {
  description = "Token API lengkap: user<id>@pve!terraform=<secret>"
  type        = string
  sensitive   = true
}

variable "pool_id" {
  description = "Resource pool milikmu, mis. user<id>"
  type        = string
}

variable "node_name" {
  type    = string
  default = "proxmox"
}

variable "hostname" {
  type    = string
  default = "kriya-staging"
}

variable "datastore_id" {
  type    = string
  default = "hdd2TB"
}

variable "template_file_id" {
  type    = string
  default = "local:vztmpl/debian-12-standard_12.12-1_amd64.tar.zst"
}

variable "memory_mb" {
  type    = number
  default = 2048 # naik dari 512 untuk K3s (lihat fase 7)
}

variable "cpu_cores" {
  type    = number
  default = 2
}

variable "ssh_public_key" {
  description = "Isi kunci SSH PUBLIK (satu baris, diawali ssh-ed25519)"
  type        = string
}
