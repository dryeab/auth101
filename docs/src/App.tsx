import Dashboard from "./pages/dashboard";
import { ThemeProvider } from "./components/theme-provider";

function App() {
  return (
    <ThemeProvider>
      <div className="flex min-h-svh flex-col items-center justify-center">
        <Dashboard />
      </div>
    </ThemeProvider>
  );
}

export default App;
