import { Route, Routes } from 'react-router-dom'
import { Layout } from './components/Layout'
import Customers from './pages/Customers'
import Overview from './pages/Overview'
import Products from './pages/Products'
import Sales from './pages/Sales'
import Stream from './pages/Stream'

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Overview />} />
        <Route path="sales" element={<Sales />} />
        <Route path="products" element={<Products />} />
        <Route path="customers" element={<Customers />} />
        <Route path="stream" element={<Stream />} />
        <Route path="*" element={<p className="text-sm text-ink-soft">Page not found.</p>} />
      </Route>
    </Routes>
  )
}
