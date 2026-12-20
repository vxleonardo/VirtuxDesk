# Extras da recriação

Peças que faltavam depois das frentes principais, escritas do zero pelo
método entender e recriar: estuda-se como a função se comporta nos
programas de referência e escreve-se código novo, sem copiar código de
nenhum outro projeto.

## Arquivos

| Arquivo | O que faz |
| --- | --- |
| `vd_display_virtual.py` | Display virtual: politica e ciclo de vida, sem instalar driver. Modos desligado, quando_precisar (padrao) e sempre; indice 0 reservado pro headless (1920x1080 a 60 Hz, so sem monitor fisico), extras a partir de 1; modo de tela validado (largura 640 a 7680, altura 480 a 4320, 24 a 240 Hz), teto de 1 a 4 (padrao 2), criar so com driver pronto pelo backend injetavel, trocar modo so de monitor ligado e encerrar a sessao desliga o que ela criou no quando_precisar. Backend padrao so registra o que faria. Estado no diretorio de dados do usuario, fora do repo. |
| `vd_impressora.py` | Impressora virtual: modos de entrada recusar, perguntar (padrao), padrao automatico e indicada automatico, permissao da sessao mandando primeiro, trabalho validado (paginas 1 a 999, copias 1 a 20, teto local de tamanho), fila com estados e transicoes fechadas. Nunca instala driver nem imprime de verdade: so politica e fila, estado no diretorio de dados do usuario, fora do repo. |
| `vd_dois_fatores.py` | Dois fatores (2FA) TOTP RFC 6238: ativação com segredo mostrado uma vez e URI otpauth, verificação na janela de um passo pra cada lado, 8 códigos de recuperação de uso único guardados só como sha256, freio de 5 erros com espera de 60 s e desligar só com código válido. Segredo em arquivo separado restrito no diretório de dados do usuário, fora do repo, e nunca sai nas visões. |
| `vd_atualizador.py` | Verificação de atualização (updater): política local (manual, automático ou nunca; intervalo de 1 a 30 dias, padrão 7; canal estável ou teste) e estado no diretório de dados do usuário, fora do repo. Fonte do manifesto injetável; manifesto só vale com versão maior, endereço https, sha256 válido e tamanho positivo. Estados em linguagem simples: em dia, disponível, obrigatória, adiada, esperando a sessão acabar, desligado e erro. Adiar por horas, instalar nunca com sessão ativa (nem atualização obrigatória), conferência de sha256 de pacote já baixado e plano de instalação em 5 passos. Este módulo só verifica e decide: não baixa, não instala e não executa nada. |

## Pendentes desta frente

- nenhum: frente de extras fechada (atualizador, 2FA, impressora virtual e display virtual).
