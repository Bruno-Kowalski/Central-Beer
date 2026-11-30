# Documentação — CentralBeer

Esta pasta reúne a documentação do CentralBeer: o planejamento da Fase 1 (visão, modelagem, arquitetura, contrato da API, protótipos) e os registros da implementação na Fase 2 (API, integração externa, decisões de arquitetura e rastreabilidade).

Os PDFs da Fase 1 foram mantidos como registro do planejamento. Quando a implementação mudou uma decisão deles, a mudança está explicada no README da pasta correspondente e nos [ADRs](modelagem/arquitetura/decisoes/README.md).

## Fase 2 — implementação

| Documento | Conteúdo |
| --- | --- |
| [API REST](api/README.md) | Convenções, autenticação JWT, endpoints por módulo, perfis, filtros e exemplos |
| [Integração Externa](integracao/README.md) | Emissão de NFC-e pela Focus NFe: fluxo, falhas, configuração e modo simulado |
| [Decisões de arquitetura (ADRs)](modelagem/arquitetura/decisoes/README.md) | Monólito com SPA, banco, services, JWT, pagamentos, Focus NFe, hospedagem e desconto |
| [Matriz de Rastreabilidade](rastreabilidade/matriz-de-rastreabilidade.md) | Funcionalidades × casos de uso × entidades × componentes × endpoints × testes |
| [Segurança](seguranca/README.md) | Bandit, pip-audit e OWASP ZAP: achados, correções, riscos aceitos e reteste |
| Swagger (produção) | https://centralbeer-api.onrender.com/api/docs/ |

## Fase 1 — planejamento

- [Documento de Visão](visao/README.md)
- [Modelagem](modelagem/README.md): arquitetura, banco de dados, casos de uso e diagrama de classes
- [Contrato Inicial da API](api/README.md#contrato-da-fase-1)
- [Plano de Integração Externa (Open Food Facts, substituído)](integracao/README.md)
- [Protótipos e Identidade Visual](prototipos/README.md)
- [Planejamento](planejamento/README.md)
