import { createContext, useContext } from 'react'

// The "right rail" slot: Shell renders an empty element above the cache console and puts it here, so a page
// can portal content into it (the product page puts its product card there). The portal unmounts with the
// page, so every other page's rail is just the console. `null` until the slot element has mounted.
export const RailTopContext = createContext(null)
export const useRailTop = () => useContext(RailTopContext)
