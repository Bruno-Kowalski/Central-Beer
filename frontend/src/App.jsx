import { Route, Routes } from "react-router-dom";

import Layout from "./components/Layout";
import ProtectedRoute from "./components/ProtectedRoute";
import Caixa from "./pages/Caixa";
import Estoque from "./pages/Estoque";
import Login from "./pages/Login";
import NaoEncontrada from "./pages/NaoEncontrada";
import NotasFiscais from "./pages/NotasFiscais";
import Painel from "./pages/Painel";
import Pdv from "./pages/Pdv";
import Produtos from "./pages/Produtos";
import Relatorios from "./pages/Relatorios";
import Usuarios from "./pages/Usuarios";
import Vendas from "./pages/Vendas";
import { MODULOS } from "./rotas";

/** Tela de cada módulo do menu (o caminho e o `somenteAdmin` vêm de rotas.js). */
const TELAS = {
  "/pdv": <Pdv />,
  "/produtos": <Produtos />,
  "/estoque": <Estoque />,
  "/caixa": <Caixa />,
  "/vendas": <Vendas />,
  "/notas-fiscais": <NotasFiscais />,
  "/relatorios": <Relatorios />,
  "/usuarios": <Usuarios />,
};

const rotas = (modulos) =>
  modulos.map((m) => <Route key={m.caminho} path={m.caminho} element={TELAS[m.caminho] ?? <NaoEncontrada />} />);

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />

      <Route element={<ProtectedRoute />}>
        <Route element={<Layout />}>
          <Route index element={<Painel />} />
          {rotas(MODULOS.filter((m) => !m.somenteAdmin))}

          <Route element={<ProtectedRoute somenteAdmin />}>{rotas(MODULOS.filter((m) => m.somenteAdmin))}</Route>

          <Route path="*" element={<NaoEncontrada />} />
        </Route>
      </Route>
    </Routes>
  );
}
