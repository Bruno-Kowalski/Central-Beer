import { Route, Routes } from "react-router-dom";

import Layout from "./components/Layout";
import ProtectedRoute from "./components/ProtectedRoute";
import EmConstrucao from "./pages/EmConstrucao";
import Login from "./pages/Login";
import NaoEncontrada from "./pages/NaoEncontrada";
import Painel from "./pages/Painel";
import { MODULOS } from "./rotas";

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />

      <Route element={<ProtectedRoute />}>
        <Route element={<Layout />}>
          <Route index element={<Painel />} />
          {MODULOS.filter((m) => !m.somenteAdmin).map((m) => (
            <Route key={m.caminho} path={m.caminho} element={<EmConstrucao titulo={m.nome} />} />
          ))}

          <Route element={<ProtectedRoute somenteAdmin />}>
            {MODULOS.filter((m) => m.somenteAdmin).map((m) => (
              <Route key={m.caminho} path={m.caminho} element={<EmConstrucao titulo={m.nome} />} />
            ))}
          </Route>

          <Route path="*" element={<NaoEncontrada />} />
        </Route>
      </Route>
    </Routes>
  );
}
