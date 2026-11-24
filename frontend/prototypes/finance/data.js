/*
 * FlightScout Finance — SAMPLE DATA for the low-fidelity prototype.
 *
 * Every number in this file is invented. The figures are internally consistent
 * (the P&L foots, the earnings bridge foots, the cash bridge foots) so the UI
 * can be exercised end-to-end, but they do NOT describe the real accounts of
 * FC Porto – Futebol, SAD. `data_status: "sample"` is rendered on every screen.
 *
 * The SHAPE of this object is the data contract the real financial model must
 * supply (see README.md § Data contract). All monetary values are in
 * `report.reported_unit` (thousands of euros), signed as explained per block.
 */
window.FS_FINANCE_SAMPLE = {
  data_status: "sample",
  sample_notice_pt:
    "Dados de exemplo, ilustrativos. Não correspondem às contas reais da FC Porto SAD.",

  report: {
    entity_name: "FC Porto – Futebol, SAD",
    entity_short: "FC Porto SAD",
    entity_descriptor_pt: "Sociedade Anónima Desportiva · emitente cotado · IFRS-UE",
    current_period: { label: "2024/25", start: "2024-07-01", end: "2025-06-30" },
    prior_period: { label: "2023/24", start: "2023-07-01", end: "2024-06-30" },
    reporting_currency: "EUR",
    reported_unit: { code: "EUR_THOUSANDS", label_pt: "milhares de euros (k€)", divisor_to_display: 1000 },
    display_unit: { code: "EUR_MILLIONS", label_pt: "milhões de euros (M€)", decimals: 1 },
    materiality_threshold: 2000,
    materiality_basis_pt: "|impacto| ≥ 2,0 M€ (≈ 1 % dos rendimentos operacionais de 2023/24)",
    source_documents: [
      { id: "RC-2024-25", title: "Relatório e Contas 2024/25", publisher: "FC Porto – Futebol, SAD", published_on: "2025-09-30", pages: 212, url: null },
      { id: "RC-2023-24", title: "Relatório e Contas 2023/24", publisher: "FC Porto – Futebol, SAD", published_on: "2024-09-27", pages: 204, url: null },
    ],
    prepared_by: "Analista (protótipo)",
    prepared_at: "2026-11-23",
  },

  conclusion: {
    headline_pt:
      "O regresso ao lucro em 2024/25 veio das mais-valias com passes, não da operação recorrente; a caixa desceu porque esses recebimentos pagaram dívida e juros.",
    paragraphs_pt: [
      "O resultado líquido passou de −65,4 M€ em 2023/24 para +4,6 M€ em 2024/25 (+70,0 M€). Quase todo o ganho vem das mais-valias com transações de passes de jogadores (+61,9 M€) e da redução de gastos com pessoal e amortizações (+17,8 M€), que mais do que compensaram a queda dos prémios UEFA (−17,8 M€) com a passagem da Liga dos Campeões à Liga Europa.",
      "Excluindo as transações de passes, o resultado operacional continua fortemente negativo (−76,0 M€ vs −79,8 M€): a melhoria estrutural é de apenas 3,8 M€.",
      "A caixa caiu de 12,4 M€ para 10,0 M€. Os 74,5 M€ recebidos por transferências e os 18,6 M€ gerados pela operação foram absorvidos pelo reembolso de financiamentos (−52,0 M€), juros pagos (−12,3 M€) e aquisições de passes (−38,2 M€).",
    ],
    caveats_pt: [
      "A desagregação dos prémios UEFA dentro de «Prestações de serviços» é uma leitura do analista a partir da Nota 23, não uma linha da face da demonstração.",
      "O rendimento reconhecido com passes (100,3 M€) é superior ao recebido (74,5 M€): parte está em dívidas de clubes a receber (Nota 12).",
    ],
  },

  /* Headline comparison tiles. `kind: "reported"` lines appear on the face of the
   * statements; `kind: "derived"` lines are analyst computations and are flagged. */
  kpis: [
    { id: "op_income", label_pt: "Rendimentos operacionais", value_prior: 232300, value_current: 283300, up_is_good: true, kind: "reported", source_ref: "DR, p. 96" },
    { id: "op_result", label_pt: "Resultado operacional", value_prior: -44600, value_current: 21400, up_is_good: true, kind: "reported", source_ref: "DR, p. 96" },
    { id: "net_result", label_pt: "Resultado líquido do período", value_prior: -65400, value_current: 4600, up_is_good: true, kind: "reported", source_ref: "DR, p. 96" },
    { id: "closing_cash", label_pt: "Caixa e equivalentes no fim do período", value_prior: 12400, value_current: 10000, up_is_good: true, kind: "reported", source_ref: "DFC, p. 100" },
    { id: "op_result_ex_players", label_pt: "Resultado operacional excl. transações de passes", value_prior: -79800, value_current: -76000, up_is_good: true, kind: "derived", formula_pt: "Resultado operacional − rendimentos com passes + gastos com passes", source_ref: "Cálculo do analista" },
  ],

  /* Summary income statement, as reported (expenses negative). `level` controls indentation. */
  summary_lines: [
    { label_pt: "Vendas e prestações de serviços", value_prior: 184100, value_current: 172600, level: 1 },
    { label_pt: "Rendimentos com transações de passes de jogadores", value_prior: 38400, value_current: 100300, level: 1 },
    { label_pt: "Outros rendimentos operacionais", value_prior: 9800, value_current: 10400, level: 1 },
    { label_pt: "Total de rendimentos operacionais", value_prior: 232300, value_current: 283300, level: 0, subtotal: true },
    { label_pt: "Gastos com o pessoal", value_prior: -116900, value_current: -106300, level: 1 },
    { label_pt: "Amortizações e perdas por imparidade de passes de jogadores", value_prior: -85100, value_current: -77900, level: 1 },
    { label_pt: "Fornecimentos e serviços externos e outros gastos", value_prior: -71700, value_current: -74800, level: 1 },
    { label_pt: "Gastos com transações de passes de jogadores", value_prior: -3200, value_current: -2900, level: 1 },
    { label_pt: "Resultado operacional", value_prior: -44600, value_current: 21400, level: 0, subtotal: true },
    { label_pt: "Resultados financeiros", value_prior: -19600, value_current: -13700, level: 1 },
    { label_pt: "Resultado antes de impostos", value_prior: -64200, value_current: 7700, level: 0, subtotal: true },
    { label_pt: "Imposto sobre o rendimento do período", value_prior: -1200, value_current: -3100, level: 1 },
    { label_pt: "Resultado líquido do período", value_prior: -65400, value_current: 4600, level: 0, subtotal: true, total: true },
  ],

  /* Earnings bridge: prior-year net result → drivers → current-year net result.
   * Driver values are REPORTED MAGNITUDES (positive numbers) with `nature`
   * "income" or "expense". The UI computes:
   *   impact_on_profit = (value_current − value_prior) × (nature === "expense" ? −1 : 1)
   * Drivers whose |impact| < report.materiality_threshold are grouped as "Outros". */
  earnings_bridge: {
    start: { label_pt: "Resultado líquido 2023/24", short_label_pt: "Resultado líquido 2023/24", value: -65400, source_ref: "RC-2023-24, DR, p. 92" },
    end: { label_pt: "Resultado líquido 2024/25", short_label_pt: "Resultado líquido 2024/25", value: 4600, source_ref: "RC-2024-25, DR, p. 96" },
    drivers: [
      {
        id: "uefa_prizes",
        short_label_pt: "Prémios UEFA",
        group: "operating",
        accounting_label_pt: "Prestações de serviços — prémios de participação em competições UEFA",
        statement: "DR",
        statement_line_pt: "Prestações de serviços",
        disaggregation_note: "Nota 23",
        standard_ref: "IFRS 15",
        nature: "income",
        value_prior: 54300,
        value_current: 36500,
        calculation: {
          formula_pt: "Impacto = prémios UEFA 2024/25 − prémios UEFA 2023/24",
          inputs: [
            { label_pt: "Prémios UEFA 2024/25 (Nota 23)", value: 36500 },
            { label_pt: "Prémios UEFA 2023/24 (Nota 23)", value: 54300 },
          ],
        },
        reported_fact_pt:
          "A rubrica «Prestações de serviços» totalizou 172 600 k€ (2023/24: 184 100 k€). A Nota 23 desagrega os prémios de participação em competições UEFA em 36 500 k€ (2023/24: 54 300 k€).",
        interpretation: {
          text_pt:
            "A queda de 17,8 M€ é um efeito de competição: participação na Liga Europa em 2024/25 em vez da Liga dos Campeões em 2023/24. Não reflete perda comercial. A recorrência depende da qualificação desportiva de cada época, pelo que tratamos esta linha como volátil.",
          author: "Analista (protótipo)",
          date: "2026-11-23",
          confidence: "alta",
          method_pt: "Desagregação por nota; a face da DR não separa prémios UEFA.",
        },
        sources: [
          { document_id: "RC-2024-25", page: 96, table_pt: "Demonstração dos resultados por naturezas" },
          { document_id: "RC-2024-25", page: 161, note: "Nota 23", table_pt: "Vendas e prestações de serviços — desagregação" },
        ],
      },
      {
        id: "other_services",
        short_label_pt: "Bilhética, TV e comercial",
        group: "operating",
        accounting_label_pt: "Vendas e prestações de serviços — bilhética, direitos televisivos, patrocínios e outros (excl. prémios UEFA)",
        statement: "DR",
        statement_line_pt: "Vendas e prestações de serviços",
        disaggregation_note: "Nota 23",
        standard_ref: "IFRS 15",
        nature: "income",
        value_prior: 129800,
        value_current: 136100,
        calculation: {
          formula_pt: "Impacto = (Vendas e prestações de serviços − prémios UEFA) 2024/25 − idem 2023/24",
          inputs: [
            { label_pt: "Vendas e prestações de serviços 2024/25", value: 172600 },
            { label_pt: "− prémios UEFA 2024/25", value: -36500 },
            { label_pt: "Vendas e prestações de serviços 2023/24", value: 184100 },
            { label_pt: "− prémios UEFA 2023/24", value: -54300 },
          ],
        },
        reported_fact_pt:
          "Nota 23: bilhética 41 200 k€ (2023/24: 38 900 k€); direitos de transmissão televisiva 48 300 k€ (46 800 k€); patrocínios e publicidade 31 700 k€ (29 600 k€); outras prestações 14 900 k€ (14 500 k€).",
        interpretation: {
          text_pt:
            "Crescimento de 6,3 M€ (+4,9 %) distribuído por bilhética, TV e patrocínios. É a componente mais recorrente dos rendimentos e cresce em linha com a inflação de preços de bilhetes e novos contratos comerciais.",
          author: "Analista (protótipo)",
          date: "2026-11-23",
          confidence: "alta",
          method_pt: "Resíduo da linha após retirar os prémios UEFA.",
        },
        sources: [
          { document_id: "RC-2024-25", page: 96, table_pt: "Demonstração dos resultados por naturezas" },
          { document_id: "RC-2024-25", page: 161, note: "Nota 23", table_pt: "Vendas e prestações de serviços — desagregação" },
        ],
      },
      {
        id: "player_gains",
        short_label_pt: "Mais-valias com passes",
        group: "players",
        accounting_label_pt: "Rendimentos com transações de passes de jogadores",
        statement: "DR",
        statement_line_pt: "Rendimentos com transações de passes de jogadores",
        disaggregation_note: "Nota 24",
        standard_ref: "IAS 38 (desreconhecimento de ativos intangíveis)",
        nature: "income",
        value_prior: 38400,
        value_current: 100300,
        calculation: {
          formula_pt: "Impacto = rendimentos com passes 2024/25 − rendimentos com passes 2023/24",
          inputs: [
            { label_pt: "Rendimentos com transações de passes 2024/25", value: 100300 },
            { label_pt: "Rendimentos com transações de passes 2023/24", value: 38400 },
          ],
        },
        reported_fact_pt:
          "Rendimentos com transações de passes de jogadores de 100 300 k€ (2023/24: 38 400 k€). A Nota 24 lista as alienações do período e o respetivo valor líquido contabilístico abatido.",
        interpretation: {
          text_pt:
            "Explica 88 % da melhoria do resultado. O rendimento é a diferença entre o preço de venda e o valor líquido contabilístico do passe, pelo que jogadores formados internamente (custo ≈ 0) geram mais-valia quase integral. É não recorrente por natureza e depende da janela de mercado. Parte do preço é recebido em prestações (ver movimento de caixa).",
          author: "Analista (protótipo)",
          date: "2026-11-23",
          confidence: "alta",
          method_pt: "Linha da face da DR; sem ajustamentos.",
        },
        sources: [
          { document_id: "RC-2024-25", page: 96, table_pt: "Demonstração dos resultados por naturezas" },
          { document_id: "RC-2024-25", page: 163, note: "Nota 24", table_pt: "Rendimentos e gastos com transações de passes" },
        ],
      },
      {
        id: "staff_costs",
        short_label_pt: "Gastos com pessoal",
        group: "operating",
        accounting_label_pt: "Gastos com o pessoal",
        statement: "DR",
        statement_line_pt: "Gastos com o pessoal",
        disaggregation_note: "Nota 26",
        standard_ref: "IAS 19",
        nature: "expense",
        value_prior: 116900,
        value_current: 106300,
        calculation: {
          formula_pt: "Impacto = −(gastos com o pessoal 2024/25 − gastos com o pessoal 2023/24)",
          inputs: [
            { label_pt: "Gastos com o pessoal 2024/25", value: 106300 },
            { label_pt: "Gastos com o pessoal 2023/24", value: 116900 },
          ],
        },
        reported_fact_pt:
          "Gastos com o pessoal de 106 300 k€ (2023/24: 116 900 k€), dos quais remunerações do plantel profissional 84 100 k€ (2023/24: 94 700 k€), conforme Nota 26.",
        interpretation: {
          text_pt:
            "Redução de 10,6 M€ (−9,1 %), concentrada na massa salarial do plantel após as saídas do verão de 2024. O rácio gastos com pessoal / rendimentos excl. passes melhora de 60 % para 58 %, mas só porque os rendimentos UEFA caíram em paralelo.",
          author: "Analista (protótipo)",
          date: "2026-11-23",
          confidence: "alta",
          method_pt: "Linha da face da DR; rácio calculado pelo analista.",
        },
        sources: [
          { document_id: "RC-2024-25", page: 96, table_pt: "Demonstração dos resultados por naturezas" },
          { document_id: "RC-2024-25", page: 166, note: "Nota 26", table_pt: "Gastos com o pessoal" },
        ],
      },
      {
        id: "amortisation",
        short_label_pt: "Amortizações de passes",
        group: "players",
        accounting_label_pt: "Amortizações e perdas por imparidade de passes de jogadores",
        statement: "DR",
        statement_line_pt: "Amortizações e perdas por imparidade de passes de jogadores",
        disaggregation_note: "Nota 10",
        standard_ref: "IAS 38 / IAS 36",
        nature: "expense",
        value_prior: 85100,
        value_current: 77900,
        calculation: {
          formula_pt: "Impacto = −(amortizações e imparidades 2024/25 − amortizações e imparidades 2023/24)",
          inputs: [
            { label_pt: "Amortizações e imparidades de passes 2024/25", value: 77900 },
            { label_pt: "Amortizações e imparidades de passes 2023/24", value: 85100 },
          ],
        },
        reported_fact_pt:
          "Amortizações de passes de 74 600 k€ e perdas por imparidade de 3 300 k€ (2023/24: 79 800 k€ e 5 300 k€), total 77 900 k€ (2023/24: 85 100 k€), conforme Nota 10.",
        interpretation: {
          text_pt:
            "Menor base de passes amortizável depois das vendas de 2024 e menos imparidades. Efeito contabilístico, sem impacto em caixa; a tendência inverte-se se o investimento em novos passes (38,2 M€ pagos em 2024/25) voltar a subir.",
          author: "Analista (protótipo)",
          date: "2026-11-23",
          confidence: "média",
          method_pt: "Soma de duas rubricas da Nota 10 apresentadas numa só linha na DR.",
        },
        sources: [
          { document_id: "RC-2024-25", page: 96, table_pt: "Demonstração dos resultados por naturezas" },
          { document_id: "RC-2024-25", page: 138, note: "Nota 10", table_pt: "Passes de jogadores — movimentos do período" },
        ],
      },
      {
        id: "external_supplies",
        short_label_pt: "FSE e outros gastos",
        group: "operating",
        accounting_label_pt: "Fornecimentos e serviços externos e outros gastos operacionais",
        statement: "DR",
        statement_line_pt: "Fornecimentos e serviços externos",
        disaggregation_note: "Nota 25",
        standard_ref: "IAS 1",
        nature: "expense",
        value_prior: 71700,
        value_current: 74800,
        calculation: {
          formula_pt: "Impacto = −(FSE e outros gastos 2024/25 − FSE e outros gastos 2023/24)",
          inputs: [
            { label_pt: "FSE e outros gastos operacionais 2024/25", value: 74800 },
            { label_pt: "FSE e outros gastos operacionais 2023/24", value: 71700 },
          ],
        },
        reported_fact_pt:
          "Fornecimentos e serviços externos de 68 900 k€ e outros gastos operacionais de 5 900 k€ (2023/24: 66 200 k€ e 5 500 k€), conforme Nota 25.",
        interpretation: {
          text_pt:
            "Aumento de 3,1 M€ (+4,3 %), sobretudo em trabalhos especializados e deslocações. Crescimento próximo da inflação; não altera a leitura.",
          author: "Analista (protótipo)",
          date: "2026-11-23",
          confidence: "média",
          method_pt: "Agregação de duas linhas da DR pelo analista.",
        },
        sources: [
          { document_id: "RC-2024-25", page: 96, table_pt: "Demonstração dos resultados por naturezas" },
          { document_id: "RC-2024-25", page: 165, note: "Nota 25", table_pt: "Fornecimentos e serviços externos" },
        ],
      },
      {
        id: "net_finance",
        short_label_pt: "Resultados financeiros",
        group: "financing",
        accounting_label_pt: "Resultados financeiros (gastos de financiamento líquidos de rendimentos financeiros)",
        statement: "DR",
        statement_line_pt: "Resultados financeiros",
        disaggregation_note: "Nota 29",
        standard_ref: "IFRS 9 / IAS 23",
        nature: "expense",
        value_prior: 19600,
        value_current: 13700,
        calculation: {
          formula_pt: "Impacto = −(gastos financeiros líquidos 2024/25 − gastos financeiros líquidos 2023/24)",
          inputs: [
            { label_pt: "Gastos financeiros líquidos 2024/25", value: 13700 },
            { label_pt: "Gastos financeiros líquidos 2023/24", value: 19600 },
          ],
        },
        reported_fact_pt:
          "Gastos de financiamento de 15 100 k€ e rendimentos financeiros de 1 400 k€ (2023/24: 20 900 k€ e 1 300 k€), resultado financeiro de −13 700 k€ (2023/24: −19 600 k€), conforme Nota 29.",
        interpretation: {
          text_pt:
            "Melhoria de 5,9 M€ pela amortização antecipada de 52,0 M€ de financiamentos durante o exercício e pela descida das taxas de referência. Sustentável enquanto a dívida bruta não voltar a subir.",
          author: "Analista (protótipo)",
          date: "2026-11-23",
          confidence: "alta",
          method_pt: "Linha da face da DR.",
        },
        sources: [
          { document_id: "RC-2024-25", page: 96, table_pt: "Demonstração dos resultados por naturezas" },
          { document_id: "RC-2024-25", page: 171, note: "Nota 29", table_pt: "Rendimentos e gastos financeiros" },
        ],
      },
      {
        id: "other_income",
        short_label_pt: "Outros rendimentos",
        group: "other",
        accounting_label_pt: "Outros rendimentos operacionais",
        statement: "DR",
        statement_line_pt: "Outros rendimentos operacionais",
        disaggregation_note: "Nota 23",
        standard_ref: "IAS 1",
        nature: "income",
        value_prior: 9800,
        value_current: 10400,
        calculation: {
          formula_pt: "Impacto = outros rendimentos 2024/25 − outros rendimentos 2023/24",
          inputs: [
            { label_pt: "Outros rendimentos operacionais 2024/25", value: 10400 },
            { label_pt: "Outros rendimentos operacionais 2023/24", value: 9800 },
          ],
        },
        reported_fact_pt: "Outros rendimentos operacionais de 10 400 k€ (2023/24: 9 800 k€).",
        interpretation: { text_pt: "Variação imaterial (+0,6 M€).", author: "Analista (protótipo)", date: "2026-11-23", confidence: "alta", method_pt: "Linha da face da DR." },
        sources: [{ document_id: "RC-2024-25", page: 96, table_pt: "Demonstração dos resultados por naturezas" }],
      },
      {
        id: "player_costs",
        short_label_pt: "Gastos com passes",
        group: "players",
        accounting_label_pt: "Gastos com transações de passes de jogadores",
        statement: "DR",
        statement_line_pt: "Gastos com transações de passes de jogadores",
        disaggregation_note: "Nota 24",
        standard_ref: "IAS 38",
        nature: "expense",
        value_prior: 3200,
        value_current: 2900,
        calculation: {
          formula_pt: "Impacto = −(gastos com passes 2024/25 − gastos com passes 2023/24)",
          inputs: [
            { label_pt: "Gastos com transações de passes 2024/25", value: 2900 },
            { label_pt: "Gastos com transações de passes 2023/24", value: 3200 },
          ],
        },
        reported_fact_pt: "Gastos com transações de passes de jogadores de 2 900 k€ (2023/24: 3 200 k€): comissões de intermediação e mecanismo de solidariedade.",
        interpretation: { text_pt: "Variação imaterial (+0,3 M€).", author: "Analista (protótipo)", date: "2026-11-23", confidence: "alta", method_pt: "Linha da face da DR." },
        sources: [
          { document_id: "RC-2024-25", page: 96, table_pt: "Demonstração dos resultados por naturezas" },
          { document_id: "RC-2024-25", page: 163, note: "Nota 24", table_pt: "Rendimentos e gastos com transações de passes" },
        ],
      },
      {
        id: "income_tax",
        short_label_pt: "Imposto",
        group: "tax",
        accounting_label_pt: "Imposto sobre o rendimento do período",
        statement: "DR",
        statement_line_pt: "Imposto sobre o rendimento do período",
        disaggregation_note: "Nota 30",
        standard_ref: "IAS 12",
        nature: "expense",
        value_prior: 1200,
        value_current: 3100,
        calculation: {
          formula_pt: "Impacto = −(imposto 2024/25 − imposto 2023/24)",
          inputs: [
            { label_pt: "Imposto sobre o rendimento 2024/25", value: 3100 },
            { label_pt: "Imposto sobre o rendimento 2023/24", value: 1200 },
          ],
        },
        reported_fact_pt: "Imposto sobre o rendimento de 3 100 k€ (2023/24: 1 200 k€), essencialmente tributação autónoma e imposto diferido, conforme Nota 30.",
        interpretation: { text_pt: "Variação abaixo do limiar de materialidade (−1,9 M€); o imposto corrente é residual dado o histórico de prejuízos fiscais.", author: "Analista (protótipo)", date: "2026-11-23", confidence: "média", method_pt: "Linha da face da DR." },
        sources: [
          { document_id: "RC-2024-25", page: 96, table_pt: "Demonstração dos resultados por naturezas" },
          { document_id: "RC-2024-25", page: 173, note: "Nota 30", table_pt: "Imposto sobre o rendimento" },
        ],
      },
    ],
  },

  /* Cash bridge: opening cash → flows → closing cash, for the CURRENT period.
   * Flow values are SIGNED cash flows as reported (inflow +, outflow −).
   * `value_prior` is the same line in the comparative period, shown in the panel only.
   * Flows whose |value_current| < report.materiality_threshold are grouped as "Outros". */
  cash_bridge: {
    opening: { label_pt: "Caixa e equivalentes em 1 jul 2024", short_label_pt: "Caixa inicial 1 jul 2024", value: 12400, date: "2024-07-01", source_ref: "RC-2024-25, DFC, p. 100" },
    closing: { label_pt: "Caixa e equivalentes em 30 jun 2025", short_label_pt: "Caixa final 30 jun 2025", value: 10000, date: "2025-06-30", source_ref: "RC-2024-25, DFC, p. 100" },
    flows: [
      {
        id: "cf_operating",
        short_label_pt: "Atividades operacionais",
        group: "operating",
        accounting_label_pt: "Fluxos de caixa das atividades operacionais",
        statement: "DFC",
        statement_line_pt: "Fluxos de caixa das atividades operacionais",
        disaggregation_note: null,
        standard_ref: "IAS 7 (método direto)",
        nature: "cash_flow",
        value_prior: 9200,
        value_current: 18600,
        calculation: {
          formula_pt: "Impacto na caixa = fluxo operacional 2024/25 (como reportado)",
          inputs: [
            { label_pt: "Recebimentos de clientes", value: 176400 },
            { label_pt: "Pagamentos a fornecedores", value: -64900 },
            { label_pt: "Pagamentos ao pessoal", value: -101800 },
            { label_pt: "Outros recebimentos/pagamentos operacionais e impostos", value: 8900 },
          ],
        },
        reported_fact_pt: "Fluxos de caixa das atividades operacionais de 18 600 k€ (2023/24: 9 200 k€).",
        interpretation: { text_pt: "A operação gera caixa positiva mas insuficiente para servir a dívida (juros pagos 12,3 M€). A melhoria face a 2023/24 vem da redução da massa salarial paga.", author: "Analista (protótipo)", date: "2026-11-23", confidence: "alta", method_pt: "Subtotal da DFC." },
        sources: [{ document_id: "RC-2024-25", page: 100, table_pt: "Demonstração dos fluxos de caixa" }],
      },
      {
        id: "cf_player_receipts",
        short_label_pt: "Recebimentos de passes",
        group: "players",
        accounting_label_pt: "Recebimentos provenientes de passes de jogadores",
        statement: "DFC",
        statement_line_pt: "Fluxos de caixa das atividades de investimento — recebimentos de passes de jogadores",
        disaggregation_note: "Nota 12",
        standard_ref: "IAS 7",
        nature: "cash_flow",
        value_prior: 61000,
        value_current: 74500,
        calculation: {
          formula_pt: "Impacto na caixa = recebimentos de passes 2024/25 (como reportado)",
          inputs: [
            { label_pt: "Recebimentos de alienações do período", value: 52300 },
            { label_pt: "Recebimentos de prestações de alienações de períodos anteriores", value: 22200 },
          ],
        },
        reported_fact_pt: "Recebimentos provenientes de passes de jogadores de 74 500 k€ (2023/24: 61 000 k€). Dívidas de clubes a receber por transferências em 30 jun 2025: 58 700 k€ (Nota 12).",
        interpretation: { text_pt: "O recebimento (74,5 M€) fica 25,8 M€ abaixo do rendimento reconhecido com passes (100,3 M€): as vendas de 2024/25 foram em parte a prestações e só 52,3 M€ foram recebidos no próprio exercício. O saldo a receber de clubes subiu para 58,7 M€, com risco de crédito concentrado.", author: "Analista (protótipo)", date: "2026-11-23", confidence: "alta", method_pt: "Linha da DFC confrontada com a Nota 12 e com a DR." },
        sources: [
          { document_id: "RC-2024-25", page: 100, table_pt: "Demonstração dos fluxos de caixa" },
          { document_id: "RC-2024-25", page: 142, note: "Nota 12", table_pt: "Clientes e outras dívidas a receber — clubes" },
        ],
      },
      {
        id: "cf_player_payments",
        short_label_pt: "Pagamentos de passes",
        group: "players",
        accounting_label_pt: "Pagamentos respeitantes a passes de jogadores",
        statement: "DFC",
        statement_line_pt: "Fluxos de caixa das atividades de investimento — pagamentos de passes de jogadores",
        disaggregation_note: "Nota 10",
        standard_ref: "IAS 7",
        nature: "cash_flow",
        value_prior: -45700,
        value_current: -38200,
        calculation: {
          formula_pt: "Impacto na caixa = pagamentos de passes 2024/25 (como reportado)",
          inputs: [
            { label_pt: "Pagamentos de aquisições do período", value: -24600 },
            { label_pt: "Pagamentos de prestações de aquisições anteriores", value: -13600 },
          ],
        },
        reported_fact_pt: "Pagamentos respeitantes a passes de jogadores de 38 200 k€ (2023/24: 45 700 k€).",
        interpretation: { text_pt: "Investimento em plantel abaixo do ano anterior, coerente com a redução da base amortizável. Ainda assim absorve metade dos recebimentos de passes.", author: "Analista (protótipo)", date: "2026-11-23", confidence: "alta", method_pt: "Linha da DFC." },
        sources: [
          { document_id: "RC-2024-25", page: 100, table_pt: "Demonstração dos fluxos de caixa" },
          { document_id: "RC-2024-25", page: 138, note: "Nota 10", table_pt: "Passes de jogadores — movimentos do período" },
        ],
      },
      {
        id: "cf_capex",
        short_label_pt: "Outros investimentos",
        group: "other",
        accounting_label_pt: "Pagamentos respeitantes a ativos fixos tangíveis e outros ativos intangíveis",
        statement: "DFC",
        statement_line_pt: "Fluxos de caixa das atividades de investimento — outros",
        disaggregation_note: null,
        standard_ref: "IAS 7",
        nature: "cash_flow",
        value_prior: -2300,
        value_current: -1600,
        calculation: {
          formula_pt: "Impacto na caixa = pagamentos de capex 2024/25 (como reportado)",
          inputs: [
            { label_pt: "Ativos fixos tangíveis", value: -1100 },
            { label_pt: "Outros ativos intangíveis", value: -500 },
          ],
        },
        reported_fact_pt: "Pagamentos de ativos fixos tangíveis e outros intangíveis de 1 600 k€ (2023/24: 2 300 k€).",
        interpretation: { text_pt: "Imaterial.", author: "Analista (protótipo)", date: "2026-11-23", confidence: "alta", method_pt: "Linha da DFC." },
        sources: [{ document_id: "RC-2024-25", page: 100, table_pt: "Demonstração dos fluxos de caixa" }],
      },
      {
        id: "cf_borrowings_in",
        short_label_pt: "Financiamentos obtidos",
        group: "financing",
        accounting_label_pt: "Recebimentos provenientes de financiamentos obtidos",
        statement: "DFC",
        statement_line_pt: "Fluxos de caixa das atividades de financiamento — financiamentos obtidos",
        disaggregation_note: "Nota 17",
        standard_ref: "IAS 7 / IFRS 9",
        nature: "cash_flow",
        value_prior: 40000,
        value_current: 9000,
        calculation: {
          formula_pt: "Impacto na caixa = financiamentos obtidos 2024/25 (como reportado)",
          inputs: [{ label_pt: "Utilização de linhas de crédito bancário", value: 9000 }],
        },
        reported_fact_pt: "Recebimentos provenientes de financiamentos obtidos de 9 000 k€ (2023/24: 40 000 k€, incluindo emissão obrigacionista).",
        interpretation: { text_pt: "Sem nova emissão obrigacionista em 2024/25; o recurso a dívida nova caiu 31 M€. Sinal de desalavancagem, mas também de menor almofada de liquidez.", author: "Analista (protótipo)", date: "2026-11-23", confidence: "alta", method_pt: "Linha da DFC." },
        sources: [
          { document_id: "RC-2024-25", page: 100, table_pt: "Demonstração dos fluxos de caixa" },
          { document_id: "RC-2024-25", page: 150, note: "Nota 17", table_pt: "Financiamentos obtidos" },
        ],
      },
      {
        id: "cf_borrowings_out",
        short_label_pt: "Reembolso de financiamentos",
        group: "financing",
        accounting_label_pt: "Pagamentos respeitantes a financiamentos obtidos",
        statement: "DFC",
        statement_line_pt: "Fluxos de caixa das atividades de financiamento — reembolsos",
        disaggregation_note: "Nota 17",
        standard_ref: "IAS 7 / IFRS 9",
        nature: "cash_flow",
        value_prior: -47500,
        value_current: -52000,
        calculation: {
          formula_pt: "Impacto na caixa = reembolsos de financiamentos 2024/25 (como reportado)",
          inputs: [
            { label_pt: "Reembolso do empréstimo obrigacionista FC Porto SAD 2021-2024", value: -35000 },
            { label_pt: "Amortização de financiamentos bancários", value: -17000 },
          ],
        },
        reported_fact_pt: "Pagamentos respeitantes a financiamentos obtidos de 52 000 k€ (2023/24: 47 500 k€), incluindo o reembolso integral do empréstimo obrigacionista vencido em dezembro de 2024.",
        interpretation: { text_pt: "O maior consumidor de caixa do exercício. Os recebimentos de passes foram canalizados para reduzir dívida bruta em vez de reforçar a tesouraria: é a razão pela qual o lucro não se traduziu em caixa.", author: "Analista (protótipo)", date: "2026-11-23", confidence: "alta", method_pt: "Linha da DFC confrontada com a Nota 17." },
        sources: [
          { document_id: "RC-2024-25", page: 100, table_pt: "Demonstração dos fluxos de caixa" },
          { document_id: "RC-2024-25", page: 150, note: "Nota 17", table_pt: "Financiamentos obtidos — movimentos" },
        ],
      },
      {
        id: "cf_interest",
        short_label_pt: "Juros pagos",
        group: "financing",
        accounting_label_pt: "Juros e gastos similares pagos",
        statement: "DFC",
        statement_line_pt: "Fluxos de caixa das atividades de financiamento — juros e gastos similares",
        disaggregation_note: "Nota 29",
        standard_ref: "IAS 7",
        nature: "cash_flow",
        value_prior: -13900,
        value_current: -12300,
        calculation: {
          formula_pt: "Impacto na caixa = juros e gastos similares pagos 2024/25 (como reportado)",
          inputs: [
            { label_pt: "Juros do empréstimo obrigacionista", value: -6100 },
            { label_pt: "Juros e comissões bancárias", value: -6200 },
          ],
        },
        reported_fact_pt: "Juros e gastos similares pagos de 12 300 k€ (2023/24: 13 900 k€).",
        interpretation: { text_pt: "A cobertura dos juros pagos (12,3 M€) pelo fluxo operacional (18,6 M€) é de apenas 1,5×: a operação cobre o serviço da dívida com margem estreita.", author: "Analista (protótipo)", date: "2026-11-23", confidence: "média", method_pt: "Linha da DFC; rácio do analista." },
        sources: [{ document_id: "RC-2024-25", page: 100, table_pt: "Demonstração dos fluxos de caixa" }],
      },
      {
        id: "cf_other_financing",
        short_label_pt: "Outros de financiamento",
        group: "other",
        accounting_label_pt: "Outros recebimentos e pagamentos de atividades de financiamento",
        statement: "DFC",
        statement_line_pt: "Fluxos de caixa das atividades de financiamento — outros",
        disaggregation_note: null,
        standard_ref: "IAS 7",
        nature: "cash_flow",
        value_prior: -600,
        value_current: -400,
        calculation: {
          formula_pt: "Impacto na caixa = outros fluxos de financiamento 2024/25 (como reportado)",
          inputs: [{ label_pt: "Pagamentos de locações (IFRS 16)", value: -400 }],
        },
        reported_fact_pt: "Outros pagamentos de atividades de financiamento de 400 k€ (2023/24: 600 k€).",
        interpretation: { text_pt: "Imaterial.", author: "Analista (protótipo)", date: "2026-11-23", confidence: "alta", method_pt: "Linha da DFC." },
        sources: [{ document_id: "RC-2024-25", page: 100, table_pt: "Demonstração dos fluxos de caixa" }],
      },
    ],
  },
};
