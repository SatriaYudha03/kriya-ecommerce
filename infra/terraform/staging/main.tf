terraform {
  required_version = ">= 1.5.0"
  required_providers {
    proxmox = {
      source  = "bpg/proxmox"
      version = ">= 0.60.0"
    }
  }
}

# Provider = "penerjemah" antara Terraform dan API Proxmox.
provider "proxmox" {
  endpoint  = var.proxmox_endpoint
  api_token = var.proxmox_api_token # format: user<id>@pve!terraform=<secret>
  insecure  = true                  # sertifikat Proxmox lab self-signed
}

# Satu container Debian 12 untuk staging KRIYA.
resource "proxmox_virtual_environment_container" "staging" {
  node_name    = var.node_name
  pool_id      = var.pool_id # WAJIB: hanya pool milik sendiri yang boleh dipakai
  unprivileged = true

  initialization {
    hostname = var.hostname

    ip_config {
      ipv4 {
        address = "dhcp"
      }
    }

    # Login root HANYA lewat kunci SSH (tanpa password), supaya Ansible bisa masuk.
    user_account {
      keys = [trimspace(var.ssh_public_key)]
    }
  }

  network_interface {
    name   = "eth0"
    bridge = "vmbr0"
  }

  operating_system {
    template_file_id = var.template_file_id
    type             = "debian"
  }

  # Wajib agar K3s bisa menjalankan pod di dalam LXC (runc perlu me-mount /proc).
  # Pengaturan ini biasanya hanya boleh oleh root@pam; bila token ditolak (403),
  # minta dosen mengaktifkannya.
  features {
    nesting = true
  }

  cpu {
    cores = var.cpu_cores
  }

  memory {
    dedicated = var.memory_mb
    swap      = 512
  }

  disk {
    datastore_id = var.datastore_id # wajib hdd2TB di lab ini
    size         = 8
  }
}
