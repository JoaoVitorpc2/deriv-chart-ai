# Deriv Chart AI — app instalável para Android

Este projeto é uma **PWA** (aplicação web instalável) com interface otimizada para celular. Ela recebe uma captura do gráfico, envia a imagem para a API da OpenAI e apresenta uma leitura em português com uma das três decisões: `RISE`, `FALL` ou `AGUARDAR`.

**Importante:** o app não é oficial da Deriv, não acessa sua conta, não monitora o gráfico ao vivo e não executa compras/vendas. É uma ferramenta de análise visual de uma captura estática. A resposta não é garantia de direção ou lucro.

## O que está pronto

- Interface em português, adaptada para celular.
- Envio de imagem pela galeria ou câmera, com prévia.
- Campos para ativo, período dos candles, duração do contrato, preço e observações.
- Análise por imagem usando a API de Responses da OpenAI.
- Se o modelo não retornar uma decisão no formato exigido, o app mostra `AGUARDAR` como padrão.
- Histórico local das últimas oito análises (não guarda as imagens).
- PWA instalável no Android e arquivos básicos para uso offline da interface.
- Chave da OpenAI mantida no servidor, nunca no JavaScript do celular.
- Senha de acesso privada para evitar que qualquer pessoa use seu endpoint e gere consumo na sua API.

## Para instalar e usar no Android

O caminho mais simples é hospedar o projeto em um serviço que ofereça HTTPS. O arquivo `render.yaml` prepara a implantação no Render.

### 1. Crie uma chave de API

1. Entre em `https://platform.openai.com/api-keys`.
2. Crie uma chave de API para seu projeto e guarde-a em local seguro.
3. Confira a configuração de faturamento/limites da API na plataforma.

A assinatura do ChatGPT **não inclui automaticamente** o consumo da API. O uso da API é cobrado separadamente, conforme o modelo e o volume de imagens/texto enviados. Configure um limite de gastos no painel antes de usar.

### 2. Publique o projeto no GitHub

1. Baixe e descompacte este ZIP em um computador.
2. Crie um repositório privado no GitHub.
3. Envie os arquivos e pastas deste projeto para esse repositório. Não envie sua chave da OpenAI nem um arquivo `.env` com segredos.

### 3. Implante no Render

1. Entre em `https://render.com` e conecte o repositório privado.
2. Escolha **New > Blueprint** e selecione o repositório que contém `render.yaml`.
3. Quando o Render pedir as variáveis secretas, preencha:
   - `OPENAI_API_KEY`: sua chave criada no passo 1.
   - `APP_ACCESS_TOKEN`: crie uma senha longa e aleatória que só você conheça. Não reutilize senha de outros serviços.
   - `OPENAI_MODEL`: mantenha `gpt-6.1-terra` inicialmente. Caso seu projeto não tenha acesso a esse modelo, informe no painel um modelo com visão disponível na sua conta.
4. Conclua a implantação. O Render fornecerá um endereço HTTPS para abrir o app.

O plano gratuito do host pode suspender serviços sem uso e deixar a primeira abertura mais lenta. Consulte os limites e custos atuais do provedor antes de publicar.

### 4. Instale no celular

1. Abra o endereço HTTPS do Render no Chrome do Android.
2. Abra o menu ⋮ do Chrome.
3. Toque em **Instalar app** ou **Adicionar à tela inicial** (o nome pode variar).
4. Abra o ícone **Deriv Chart AI** na tela inicial.
5. No campo **Senha privada do app**, digite o valor configurado em `APP_ACCESS_TOKEN`. O app guarda essa senha somente no armazenamento local do navegador/aparelho.
6. Envie uma captura de tela e toque em **Analisar gráfico**.

## Executar localmente (opcional)

Requer Python 3.11 ou superior.

```bash
python -m venv .venv
# Windows:
.venv\\Scripts\\activate
# macOS/Linux:
source .venv/bin/activate
pip install -r requirements.txt
```

Defina as variáveis de ambiente `OPENAI_API_KEY`, `APP_ACCESS_TOKEN` e, opcionalmente, `OPENAI_MODEL`; depois execute:

```bash
uvicorn server:app --host 0.0.0.0 --port 8000
```

Abra `http://localhost:8000`. Para acessar pelo celular na mesma rede Wi-Fi, use o endereço IP local do computador e permita a conexão no firewall. A instalação PWA exige HTTPS (ou localhost); para uso normal no aparelho, prefira a implantação HTTPS.

## Privacidade e segurança

- A chave da OpenAI fica como variável secreta no servidor e não é enviada ao navegador.
- A senha privada do app é armazenada no navegador do aparelho para evitar digitá-la toda vez. Não compartilhe o endereço do app nem essa senha.
- As imagens são encaminhadas à API da OpenAI para gerar a resposta; não são salvas em um banco de dados por este projeto.
- O histórico local guarda somente direção, ativo, duração e horário, e pode ser apagado no próprio app.
- O servidor limita o tamanho de imagem a 8 MB e aplica um limite simples de requisições por IP. Para um serviço público/multiusuário, é necessário reforçar a proteção e o rate limiting.

## Estrutura

- `server.py`: servidor web e integração com a Responses API.
- `static/index.html`: interface.
- `static/app.js`: lógica do app no celular.
- `static/manifest.webmanifest`: configuração PWA.
- `static/sw.js`: cache da interface para uso offline limitado.
- `render.yaml`: configuração de implantação no Render.
- `.env.example`: nomes das variáveis necessárias (sem segredos reais).

## Limitação de análise

A IA avalia somente o que aparece na captura. Uma imagem estática não contém fluxo de ticks, candles futuros, dados ao vivo ou indicadores que não estejam visíveis. Para melhorar a leitura, envie uma imagem atual, nítida e com escala/preço legíveis. Use conta demo e não automatize entradas com base em um único sinal.
