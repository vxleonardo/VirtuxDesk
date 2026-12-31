#!/usr/bin/env bash
#
# VirtuxDesk Server - instalador para Linux (Debian/Ubuntu)
# =========================================================
# Instala o servidor do VirtuxDesk (hbbs + hbbr, binarios oficiais do
# rustdesk-server 1.1.16, licenca AGPL-3.0) como servicos systemd:
#
#   virtuxdesk-hbbs  (VirtuxDesk ID Server)   portas 21115/TCP e 21116/TCP+UDP
#   virtuxdesk-hbbr  (VirtuxDesk Relay Server) porta  21117/TCP
#
# Segue o checklist de seguranca da frente 5 (seguranca/frente-5-dados.md):
#   - o par de chaves e gerado NA PROPRIA maquina, na primeira subida do
#     hbbs. A chave privada nunca sai daqui por este script.
#   - o hbbs roda com exigencia de chave (-k com a chave publica): so
#     cliente com a chave certa consegue registrar ID.
#   - firewall minimo: so 21115/TCP, 21116/TCP+UDP e 21117/TCP.
#     As portas de websocket (21118 e 21119) ficam FECHADAS de proposito:
#     o VirtuxDesk nao tem cliente web.
#   - servicos com usuario proprio (virtuxdesk), reinicio automatico e
#     pasta de dados separada (/var/lib/virtuxdesk-server).
#
# O script e idempotente: pode rodar de novo que ele NAO apaga as chaves
# nem o banco existentes, e so ajusta binarios, servicos e firewall.
#
# Uso:
#   sudo ./instalar-servidor-linux.sh [endereco-publico]
#   sudo SERVIDOR_ENDERECO=desk.exemplo.com.br ./instalar-servidor-linux.sh
#
# O endereco publico e o endereco que os clientes usam pra alcancar esta
# maquina (nome DNS preferido, ou o IP publico da VPS). Se nao for
# informado, o script tenta detectar o IP publico sozinho.

set -euo pipefail

VERSAO="1.1.16"
URL_ZIP="https://github.com/rustdesk/rustdesk-server/releases/download/${VERSAO}/rustdesk-server-linux-amd64.zip"

DIR_BIN="/opt/virtuxdesk-server/bin"
DIR_DADOS="/var/lib/virtuxdesk-server"
USUARIO="virtuxdesk"

msg()  { echo -e "\n==> $*"; }
ok()   { echo "    OK: $*"; }
aviso(){ echo "    AVISO: $*" >&2; }
erro() { echo "ERRO: $*" >&2; exit 1; }

# ---------------------------------------------------------------- raiz
[ "$(id -u)" -eq 0 ] || erro "rode como root (sudo ./instalar-servidor-linux.sh)."

# ------------------------------------------------------- sistema base
command -v apt-get >/dev/null 2>&1 || erro "este instalador e para Debian/Ubuntu (apt-get nao encontrado)."
command -v systemctl >/dev/null 2>&1 || erro "systemd nao encontrado nesta maquina."

# Endereco publico: argumento, variavel de ambiente ou deteccao.
ENDERECO="${1:-${SERVIDOR_ENDERECO:-}}"
if [ -z "$ENDERECO" ]; then
    ENDERECO="$(curl -fsS --max-time 5 https://api.ipify.org 2>/dev/null || true)"
fi
if [ -z "$ENDERECO" ]; then
    ENDERECO="$(hostname -I 2>/dev/null | awk '{print $1}')"
fi
[ -n "$ENDERECO" ] || erro "nao consegui descobrir o endereco publico. Rode de novo informando: sudo ./instalar-servidor-linux.sh IP_OU_NOME_DA_VPS"
aviso "endereco publico usado no servidor: $ENDERECO"
aviso "se o endereco certo for um nome DNS, rode de novo com ele: sudo SERVIDOR_ENDERECO=desk.exemplo.com.br $0"

# ---------------------------------------------------------- pacotes
FALTAM=""
command -v curl  >/dev/null 2>&1 || FALTAM="$FALTAM curl"
command -v unzip >/dev/null 2>&1 || FALTAM="$FALTAM unzip"
if [ -n "$FALTAM" ]; then
    msg "Instalando pacotes necessarios:$FALTAM"
    apt-get update -qq
    # shellcheck disable=SC2086
    apt-get install -y -qq $FALTAM ca-certificates >/dev/null
    ok "pacotes instalados"
fi

# ------------------------------------------------- usuario e pastas
msg "Preparando usuario e pastas"
if ! id "$USUARIO" >/dev/null 2>&1; then
    useradd --system --home-dir "$DIR_DADOS" --no-create-home \
            --shell /usr/sbin/nologin "$USUARIO"
    ok "usuario de servico '$USUARIO' criado"
else
    ok "usuario '$USUARIO' ja existe"
fi
install -d -m 0755 "$DIR_BIN"
install -d -m 0750 -o "$USUARIO" -g "$USUARIO" "$DIR_DADOS"
ok "pastas prontas: $DIR_BIN e $DIR_DADOS"

# ------------------------------------------------------------ binarios
if [ -x "$DIR_BIN/hbbs" ] && [ -x "$DIR_BIN/hbbr" ]; then
    ok "binarios ja instalados em $DIR_BIN, mantendo os atuais"
else
    msg "Baixando o rustdesk-server $VERSAO (linux-amd64)"
    TMP="$(mktemp -d)"
    trap 'rm -rf "$TMP"' EXIT
    curl -fL --retry 3 -o "$TMP/servidor.zip" "$URL_ZIP"
    unzip -q -o "$TMP/servidor.zip" -d "$TMP/extraido"
    # O zip oficial traz os binarios dentro de uma subpasta; localizar
    # pelo nome em vez de chutar o caminho.
    HBBS_SRC="$(find "$TMP/extraido" -type f -name hbbs | head -n 1)"
    HBBR_SRC="$(find "$TMP/extraido" -type f -name hbbr | head -n 1)"
    [ -n "$HBBS_SRC" ] && [ -n "$HBBR_SRC" ] || erro "hbbs/hbbr nao encontrados dentro do zip baixado."
    install -m 0755 "$HBBS_SRC" "$DIR_BIN/hbbs"
    install -m 0755 "$HBBR_SRC" "$DIR_BIN/hbbr"
    ok "binarios instalados em $DIR_BIN"
fi

# -------------------------------------------------------------- chaves
# Passo zero do checklist: o par nasce nesta maquina. Se ja existir,
# ele e mantido (chave nova = reconfigurar todos os clientes).
if [ -f "$DIR_DADOS/id_ed25519.pub" ]; then
    ok "par de chaves ja existe em $DIR_DADOS, mantendo"
else
    msg "Gerando o par de chaves do servidor nesta maquina"
    # O hbbs gera id_ed25519 e id_ed25519.pub na pasta de trabalho logo
    # na subida. Sobe por alguns segundos so pra gerar e encerra.
    runuser -u "$USUARIO" -- bash -c \
        "cd '$DIR_DADOS' && timeout --signal=TERM 5 '$DIR_BIN/hbbs' >/dev/null 2>&1" \
        || true
    [ -f "$DIR_DADOS/id_ed25519.pub" ] || erro "o hbbs nao gerou as chaves. Veja o LEIA-ME-LINUX.txt."
    chown "$USUARIO:$USUARIO" "$DIR_DADOS"/id_ed25519*
    chmod 600 "$DIR_DADOS/id_ed25519"
    chmod 644 "$DIR_DADOS/id_ed25519.pub"
    ok "chaves geradas em $DIR_DADOS"
fi
CHAVE_PUBLICA="$(tr -d '[:space:]' < "$DIR_DADOS/id_ed25519.pub")"
[ -n "$CHAVE_PUBLICA" ] || erro "chave publica vazia em $DIR_DADOS/id_ed25519.pub."

# ------------------------------------------------------------- systemd
msg "Criando os servicos systemd"
cat > /etc/systemd/system/virtuxdesk-hbbs.service <<EOF
[Unit]
Description=VirtuxDesk ID Server (hbbs)
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=$USUARIO
Group=$USUARIO
WorkingDirectory=$DIR_DADOS
# -r anuncia o endereco do relay pros clientes.
# -k liga a exigencia de chave: so registra ID o cliente que tem esta
# chave publica. NUNCA usar "-k _": isso DESLIGA a verificacao.
ExecStart=$DIR_BIN/hbbs -r $ENDERECO -k $CHAVE_PUBLICA
Restart=always
RestartSec=5
NoNewPrivileges=true
PrivateTmp=true

[Install]
WantedBy=multi-user.target
EOF

cat > /etc/systemd/system/virtuxdesk-hbbr.service <<EOF
[Unit]
Description=VirtuxDesk Relay Server (hbbr)
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=$USUARIO
Group=$USUARIO
WorkingDirectory=$DIR_DADOS
ExecStart=$DIR_BIN/hbbr
Restart=always
RestartSec=5
NoNewPrivileges=true
PrivateTmp=true

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable --now virtuxdesk-hbbs.service virtuxdesk-hbbr.service >/dev/null
systemctl restart virtuxdesk-hbbs.service virtuxdesk-hbbr.service
ok "servicos virtuxdesk-hbbs e virtuxdesk-hbbr ativos"

# ------------------------------------------------------------ firewall
msg "Liberando as portas do servico (21115/TCP, 21116/TCP+UDP, 21117/TCP)"
FIREWALL_OK=0
if command -v ufw >/dev/null 2>&1; then
    ufw allow 21115/tcp >/dev/null
    ufw allow 21116/tcp >/dev/null
    ufw allow 21116/udp >/dev/null
    ufw allow 21117/tcp >/dev/null
    FIREWALL_OK=1
    ok "regras criadas no ufw"
fi
if command -v firewall-cmd >/dev/null 2>&1 && firewall-cmd --state >/dev/null 2>&1; then
    firewall-cmd --permanent --add-port=21115/tcp >/dev/null
    firewall-cmd --permanent --add-port=21116/tcp >/dev/null
    firewall-cmd --permanent --add-port=21116/udp >/dev/null
    firewall-cmd --permanent --add-port=21117/tcp >/dev/null
    firewall-cmd --reload >/dev/null
    FIREWALL_OK=1
    ok "regras criadas no firewalld"
fi
if [ "$FIREWALL_OK" -eq 0 ]; then
    aviso "nenhum firewall local (ufw/firewalld) encontrado."
    aviso "libere as portas 21115/TCP, 21116/TCP+UDP e 21117/TCP no painel"
    aviso "da provedora da VPS, se ela tiver firewall proprio."
fi
# As portas 21118/TCP e 21119/TCP (websocket) ficam fechadas de
# proposito, conforme o checklist de seguranca: sem cliente web.

# --------------------------------------------------------------- final
sleep 2
STATUS_HBBS="$(systemctl is-active virtuxdesk-hbbs.service || true)"
STATUS_HBBR="$(systemctl is-active virtuxdesk-hbbr.service || true)"

echo
echo "================================================================"
echo "  VirtuxDesk Server instalado"
echo "  hbbs (ID):     $STATUS_HBBS"
echo "  hbbr (relay):  $STATUS_HBBR"
echo "  Endereco:      $ENDERECO"
echo
echo "  CHAVE PUBLICA DO SERVIDOR (e o campo Key dos clientes):"
echo
echo "  $CHAVE_PUBLICA"
echo
echo "================================================================"
echo "  Configure cada VirtuxDesk em Configuracoes > Rede >"
echo "  Servidor ID/Relay:"
echo "    Servidor de ID: $ENDERECO"
echo "    Key: a chave publica acima"
echo "    Relay e API: deixar em branco"
echo "  O status do cliente tem que virar 'Pronto para conexoes'."
echo
echo "  FACA BACKUP das chaves e do banco em $DIR_DADOS"
echo "  (id_ed25519, id_ed25519.pub e db_v2.sqlite3)."
echo "  Se a chave mudar, todos os clientes sao reconfigurados."
echo "================================================================"
