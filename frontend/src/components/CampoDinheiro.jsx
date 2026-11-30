import { paraCentavos } from "../utils/formatacao";

/**
 * Campo de valor em reais. O texto digitado fica livre ("47,5", "47.50");
 * `aoMudar` recebe { texto, centavos } (centavos = null se inválido).
 */
export default function CampoDinheiro({ id, texto, aoMudar, invalido, ...resto }) {
  return (
    <div className="input-group">
      <span className="input-group-text">R$</span>
      <input
        id={id}
        className={`form-control ${invalido ? "is-invalid" : ""}`}
        inputMode="decimal"
        placeholder="0,00"
        autoComplete="off"
        value={texto}
        onChange={(e) => aoMudar({ texto: e.target.value, centavos: paraCentavos(e.target.value) })}
        {...resto}
      />
    </div>
  );
}
