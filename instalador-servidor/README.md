# VirtuxDesk Server — Setup próprio (Windows)

Instalador Inno Setup que empacota o servidor do VirtuxDesk (hbbs + hbbr,
binários oficiais do rustdesk-server 1.1.16, AGPL-3.0) como serviços do
Windows com a marca Virtux.

## O que o instalador faz

- Instala em `C:\Program Files\VirtuxDeskServer` (pasta `bin` com os
  binários, pasta `logs`).
- Registra os serviços `VirtuxDeskHBBS` (VirtuxDesk ID Server) e
  `VirtuxDeskHBBR` (VirtuxDesk Relay Server) via NSSM, início automático.
- Cria as regras de firewall: 21115/TCP, 21116/TCP+UDP, 21118/TCP (hbbs)
  e 21117/TCP, 21119/TCP (hbbr). A desinstalação remove serviços e regras.
- Instala o atalho **Status do Servidor VirtuxDesk** (menu Iniciar):
  mostra o estado dos serviços, os IPs da máquina (inclui Tailscale) e a
  chave pública `id_ed25519.pub`, que é o campo Key dos clientes.

## Como gerar

Actions → **Build Instalador do Servidor (Inno Setup)** → Run workflow
(tag padrão `server-setup`). O workflow baixa os binários oficiais e o
NSSM 2.24, compila o `virtuxdesk-server.iss` e publica
`VirtuxDesk-Server-Setup.exe` na release indicada.

## Observações

- A chave do servidor é gerada pelo hbbs na primeira execução e fica em
  `bin\id_ed25519(.pub)`. Backup obrigatório das chaves e do banco
  `db_v2.sqlite3`: chave nova = reconfigurar todos os clientes.
- Se o Setup oficial do RustDesk Server estiver instalado na mesma
  máquina, pare os serviços dele antes: os dois brigam pelas mesmas
  portas 21115–21119.
- A variante de produção (VPS Linux) usa os mesmos binários com systemd;
  o checklist dela está no relatório da frente 5 da auditoria de
  segurança (`seguranca/frente-5-dados.md`).
