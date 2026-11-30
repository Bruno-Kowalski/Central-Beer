import { describe, expect, it } from "vitest";

import { centavosParaTexto, formatarCentavos, formatarData, paraCentavos } from "./formatacao";

describe("formatarCentavos", () => {
  it("formata centavos inteiros em reais", () => {
    expect(formatarCentavos(4750)).toBe("R$ 47,50");
    expect(formatarCentavos(5)).toBe("R$ 0,05");
    expect(formatarCentavos(123456)).toBe("R$ 1.234,56");
    expect(formatarCentavos(-100)).toBe("-R$ 1,00");
    expect(formatarCentavos(null)).toBe("—");
  });
});

describe("paraCentavos", () => {
  it("aceita os formatos que o atendente digita", () => {
    expect(paraCentavos("47,50")).toBe(4750);
    expect(paraCentavos("47.50")).toBe(4750);
    expect(paraCentavos("1.234,56")).toBe(123456);
    expect(paraCentavos("R$ 10")).toBe(1000);
    expect(paraCentavos("0,1")).toBe(10);
  });

  it("devolve null para texto inválido ou vazio", () => {
    expect(paraCentavos("")).toBeNull();
    expect(paraCentavos("abc")).toBeNull();
  });

  it("não acumula erro de ponto flutuante", () => {
    expect(paraCentavos("0,29")).toBe(29); // 0.29 * 100 = 28.999999999999996 em float
  });
});

it("formata datas e valores editáveis", () => {
  expect(formatarData("2026-11-30")).toBe("30/11/2026");
  expect(centavosParaTexto(4750)).toBe("47,50");
  expect(centavosParaTexto(null)).toBe("");
});
