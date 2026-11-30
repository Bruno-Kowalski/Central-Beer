import { Route, Routes } from "react-router-dom";

import Layout from "./components/Layout";
import ProtectedRoute from "./components/ProtectedRoute";
import Caixa from "./pages/Caixa";
import EmConstrucao from "./pages/EmConstrucao";
import Login from "./pages/Login";
import NaoEncontrada from "./pages/NaoEncontrada";
import Painel from "./pages/Painel";
import Pdv from "./pages/Pdv";
import { MODULOS } from "./rotas";

/** Telas já implementadas; as demais mostram "em construção". */
const TELAS = {
  "/pdv": <Pdv />,
  "/caixa": <Caixa />,
};

const tela = (modulo) => TELAS[modulo.caminho] ?? <EmConstrucao titulo={modulo.nome} />;

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />

      <Route element={<ProtectedRoute />}>
        <Route element={<Layout />}>
          <Route index element={<Painel />} />
          {MODULOS.filter((m) => !m.somenteAdmin).map((m) => (
            <Route key={m.caminho} path={m.caminho} element={tela(m)} />
          ))}

          <Route element={<ProtectedRoute somenteAdmin />}>
            {MODULOS.filter((m) => m.somenteAdmin).map((m) => (
              <Route key={m.caminho} path={m.caminho} element={tela(m)} />
            ))}
          </Route>

          <Route path="*" element={<NaoEncontrada />} />
        </Route>
      </Route>
    </Routes>
  );
}
