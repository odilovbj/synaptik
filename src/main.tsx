import { createRoot } from 'react-dom/client'; import './ui/styles.css'; import App from './app'; import { applySettings, load } from './core/store'; import { startPlatform } from './core/platform';
applySettings(); createRoot(document.getElementById('root')!).render(<App />); startPlatform().then(load);
