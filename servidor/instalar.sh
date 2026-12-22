#!/usr/bin/env bash
# Instala o Portal de conteúdo numa VPS Ubuntu (testado para 20.04) com Apache2.
# Uso, como root:  ADMIN_EMAIL=<email do administrador> bash instalar.sh
# Pode rodar de novo sem problema (não apaga usuários nem troca segredos já criados).
set -euo pipefail

DOMINIO="${DOMINIO:-conteudo.prosperar.org.br}"
ADMIN_EMAIL="${ADMIN_EMAIL:?Informe o e-mail do administrador: ADMIN_EMAIL=... bash instalar.sh}"
EMAIL_CERT="${EMAIL_CERT:-$ADMIN_EMAIL}"      # e-mail de avisos do Let's Encrypt
PORTA="${PORTA:-8787}"                        # porta interna (só 127.0.0.1)
REPO="${REPO:-https://github.com/thomazmorganti-rgb/portal-postagens.git}"
DIR=/opt/portal-conteudo
DADOS=/var/lib/portal-conteudo
ENVF=/etc/portal-conteudo.env

[ "$(id -u)" = 0 ] || { echo "Rode como root."; exit 1; }
echo "==> Domínio: $DOMINIO  | admin: $ADMIN_EMAIL  | porta interna: $PORTA"
if ss -ltn "sport = :$PORTA" | grep -q LISTEN && ! systemctl is-active --quiet portal-conteudo; then
  echo "A porta $PORTA já está em uso. Rode de novo com outra, ex.: PORTA=8790 bash instalar.sh"; exit 1; fi

echo "==> Pacotes"
apt-get update -qq
apt-get install -y -qq git curl ca-certificates openssl apache2 certbot python3-certbot-apache >/dev/null
if ! command -v node >/dev/null || [ "$(node -p 'process.versions.node.split(".")[0]')" -lt 20 ]; then
  curl -fsSL https://deb.nodesource.com/setup_20.x | bash - >/dev/null
  apt-get install -y -qq nodejs >/dev/null
fi
echo "    Node $(node --version)"

echo "==> Usuário de sistema e pastas"
id portal >/dev/null 2>&1 || useradd --system --home "$DIR" --shell /usr/sbin/nologin portal
mkdir -p "$DADOS"; chown portal:portal "$DADOS"; chmod 700 "$DADOS"
if [ -d "$DIR/.git" ]; then sudo -u portal git -C "$DIR" pull -q --ff-only
else rm -rf "$DIR"; git clone -q --depth 1 "$REPO" "$DIR"; chown -R portal:portal "$DIR"; fi

SENHA_NOVA=""
if [ ! -f "$ENVF" ]; then
  echo "==> Segredos"
  SENHA_NOVA="$(openssl rand -base64 12 | tr -d '/+=' | cut -c1-14)"
  umask 077
  cat > "$ENVF" <<EOT
ADMIN_EMAIL=$ADMIN_EMAIL
ADMIN_SENHA_INICIAL=$SENHA_NOVA
SESSAO_SEGREDO=$(openssl rand -hex 32)
PORTAL_DADOS=$DADOS/usuarios.json
PORTA=$PORTA
HOST=127.0.0.1
EOT
  umask 022
fi

echo "==> Serviço"
cat > /etc/systemd/system/portal-conteudo.service <<EOT
[Unit]
Description=Portal de conteúdo (Prosperar)
After=network.target

[Service]
User=portal
EnvironmentFile=$ENVF
WorkingDirectory=$DIR
ExecStart=/usr/bin/node $DIR/servidor/servidor.mjs
Restart=always
RestartSec=3
NoNewPrivileges=true
ProtectSystem=strict
ReadWritePaths=$DADOS
ProtectHome=true
PrivateTmp=true

[Install]
WantedBy=multi-user.target
EOT
systemctl daemon-reload
systemctl enable --now portal-conteudo >/dev/null
systemctl restart portal-conteudo

echo "==> Atualização do site a cada 5 minutos (puxa do GitHub)"
cat > /usr/local/bin/portal-conteudo-atualizar <<EOT
#!/usr/bin/env bash
set -e
cd $DIR
antes=\$(git rev-parse HEAD)
sudo -u portal git pull -q --ff-only || { sudo -u portal git fetch -q --depth 1 origin main && sudo -u portal git reset -q --hard origin/main; }
depois=\$(git rev-parse HEAD)
if [ "\$antes" != "\$depois" ] && ! git diff --quiet "\$antes" "\$depois" -- functions lib servidor; then systemctl restart portal-conteudo; fi
EOT
chmod 755 /usr/local/bin/portal-conteudo-atualizar
echo "*/5 * * * * root /usr/local/bin/portal-conteudo-atualizar >/dev/null 2>&1" > /etc/cron.d/portal-conteudo

echo "==> Apache"
a2enmod -q proxy proxy_http headers ssl rewrite >/dev/null
cat > /etc/apache2/sites-available/portal-conteudo.conf <<EOT
<VirtualHost *:80>
    ServerName $DOMINIO
    ProxyPreserveHost On
    RequestHeader set X-Forwarded-Proto expr=%{REQUEST_SCHEME}
    ProxyPass        / http://127.0.0.1:$PORTA/
    ProxyPassReverse / http://127.0.0.1:$PORTA/
    ErrorLog \${APACHE_LOG_DIR}/portal-conteudo-erro.log
    CustomLog \${APACHE_LOG_DIR}/portal-conteudo-acesso.log combined
</VirtualHost>
EOT
a2ensite -q portal-conteudo >/dev/null
apache2ctl configtest
systemctl reload apache2

echo "==> Certificado HTTPS (Let's Encrypt)"
if certbot --apache -d "$DOMINIO" -m "$EMAIL_CERT" --agree-tos --non-interactive --redirect; then
  echo "    HTTPS ativo."
else
  echo "    O certificado falhou (o DNS de $DOMINIO já aponta para esta máquina? as portas 80 e 443 estão abertas?)."
  echo "    Depois de corrigir, rode só:  certbot --apache -d $DOMINIO -m $EMAIL_CERT --agree-tos --redirect"
fi

sleep 1
if curl -fsS -o /dev/null "http://127.0.0.1:$PORTA/login"; then echo "==> Portal respondendo."; else echo "==> O serviço não respondeu: veja  journalctl -u portal-conteudo -n 50"; fi
echo
echo "Endereço: https://$DOMINIO"
if [ -n "$SENHA_NOVA" ]; then
  echo "Primeiro acesso do administrador ($ADMIN_EMAIL):"
  echo "   senha provisória: $SENHA_NOVA   (o portal pede para trocar no primeiro login)"
fi
