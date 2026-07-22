import { usePlantBootstrap } from "./hooks/usePlantBootstrap";
import { CommandCentre } from "./pages/CommandCentre";

export default function App() {
  usePlantBootstrap();
  return <CommandCentre />;
}
