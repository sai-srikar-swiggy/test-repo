import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import Layout from './components/Layout'
import Dashboard from './pages/Dashboard'
import Portfolio from './pages/Portfolio'
import Strategies from './pages/Strategies'
import Backtests from './pages/Backtests'
import RiskMonitor from './pages/RiskMonitor'
import TradeHistory from './pages/TradeHistory'
import SystemHealth from './pages/SystemHealth'
import MarketData from './pages/MarketData'

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Layout />}>
          <Route index element={<Navigate to="/dashboard" replace />} />
          <Route path="dashboard" element={<Dashboard />} />
          <Route path="portfolio" element={<Portfolio />} />
          <Route path="strategies" element={<Strategies />} />
          <Route path="backtests" element={<Backtests />} />
          <Route path="risk" element={<RiskMonitor />} />
          <Route path="trades" element={<TradeHistory />} />
          <Route path="market-data" element={<MarketData />} />
          <Route path="system" element={<SystemHealth />} />
        </Route>
      </Routes>
    </BrowserRouter>
  )
}
