output "container_id" {
  description = "VMID container yang dibuat"
  value       = proxmox_virtual_environment_container.staging.vm_id
}

output "container_ip" {
  description = "Alamat IP (DHCP) container; bisa kosong beberapa detik setelah dibuat"
  value       = try(proxmox_virtual_environment_container.staging.ipv4["eth0"], "belum diketahui")
}
