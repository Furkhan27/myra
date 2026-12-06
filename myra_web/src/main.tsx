import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { HashRouter } from 'react-router-dom';
import DailyApp from './DailyApp';
import './daily.css';

createRoot(document.getElementById('root')!).render(
  <StrictMode><HashRouter><DailyApp /></HashRouter></StrictMode>
);
