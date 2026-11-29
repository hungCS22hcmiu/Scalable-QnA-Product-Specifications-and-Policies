import React from 'react'
import ReactDOM from 'react-dom/client'
import { createHashRouter, RouterProvider } from 'react-router-dom'
import '@fontsource-variable/inter'
import './styles/tokens.css'
import './styles/base.css'
import './styles/components.css'
import Shell from './layout/Shell.jsx'
import Home from './pages/Home.jsx'
import Category from './pages/Category.jsx'
import Product from './pages/Product.jsx'
import Admin from './pages/Admin.jsx'
import Log from './pages/Log.jsx'

// HASH router, not browser router. The gateway has an SPA fallback, but the demo is driven by opening and
// duplicating many tabs by hand, and a hash route survives copy-paste and reload identically wherever it
// is served from. One less thing that can fail on stage.
const router = createHashRouter([
  {
    element: <Shell />,
    children: [
      { path: '/', element: <Home /> },
      { path: '/c/:category', element: <Category /> },
      { path: '/p/:docId', element: <Product /> },
      { path: '/admin', element: <Admin /> },
      { path: '/log', element: <Log /> },
    ],
  },
])

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <RouterProvider router={router} />
  </React.StrictMode>,
)
