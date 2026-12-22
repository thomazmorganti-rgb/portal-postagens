# Portal de conteúdo na VPS

O site é estático e vem do GitHub (`thomazmorganti-rgb/portal-postagens`). A atualização dos dados roda no Claude
(8h30, 13h30 e 19h30) e envia para o GitHub; a VPS puxa de lá a cada 5 minutos. Nenhum token do Claude fica na VPS.

## Antes
- Registro A de `conteudo.prosperar.org.br` apontando para a VPS.
- Portas 80 e 443 abertas.

## Instalar (como root)
    git clone --depth 1 https://github.com/thomazmorganti-rgb/portal-postagens.git /tmp/portal
    ADMIN_EMAIL=<email do administrador> bash /tmp/portal/servidor/instalar.sh

Variáveis opcionais: `DOMINIO` (padrão conteudo.prosperar.org.br), `EMAIL_CERT` (avisos do Let's Encrypt; padrão = ADMIN_EMAIL), `PORTA` (padrão 8787, só interna).
No fim, o script mostra a senha provisória do administrador. Passe a ele por um canal privado; o portal pede a troca no primeiro login.
Pode rodar o script de novo: ele não apaga usuários nem troca os segredos.

## O que fica na máquina
- Código: `/opt/portal-conteudo` (usuário de sistema `portal`)
- Usuários do portal: `/var/lib/portal-conteudo/usuarios.json` (senhas com PBKDF2; faça backup deste arquivo)
- Segredos: `/etc/portal-conteudo.env` (permissão 600)
- Serviço: `systemctl status portal-conteudo`; registros: `journalctl -u portal-conteudo`
- Atualização: `/etc/cron.d/portal-conteudo` roda `/usr/local/bin/portal-conteudo-atualizar` (reinicia o serviço só se o código do servidor mudar)
- Apache: `/etc/apache2/sites-available/portal-conteudo.conf` (proxy para 127.0.0.1:8787) e o `-le-ssl.conf` criado pelo certbot

## Requisitos
Ubuntu 20.04 ou mais novo, Apache2, Node.js 20+ (o script instala pelo NodeSource), git. Sem dependências do npm.
Uso: cerca de 60 MB de memória e 20 MB de disco.

## Se o repositório virar privado
Crie uma chave de leitura (deploy key) para o usuário `portal`, cadastre no GitHub e troque o endereço:
`sudo -u portal git -C /opt/portal-conteudo remote set-url origin git@github.com:thomazmorganti-rgb/portal-postagens.git`
