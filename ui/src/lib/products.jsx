import { createContext, useContext, useEffect, useState } from 'react'
import { fetchProducts } from '../api.js'

// The product list is fetched once for the whole app: the top bar's search, the home page, the category
// pages and the admin picker all read it.
const ProductsContext = createContext({ products: [], loading: true, error: null })

export function ProductsProvider({ children }) {
  const [state, setState] = useState({ products: [], loading: true, error: null })

  useEffect(() => {
    let alive = true
    fetchProducts()
      .then((products) => alive && setState({ products: products ?? [], loading: false, error: null }))
      .catch((e) => alive && setState({ products: [], loading: false, error: e.message }))
    return () => {
      alive = false
    }
  }, [])

  return <ProductsContext.Provider value={state}>{children}</ProductsContext.Provider>
}

export const useProducts = () => useContext(ProductsContext)
