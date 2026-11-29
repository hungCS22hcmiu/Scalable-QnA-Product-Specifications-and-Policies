// Display names for the nine corpus categories (the keys are the corpus's own `category` tags).
export const CATEGORIES = [
  { key: 'phones', label: 'Phones', item: 'phone' },
  { key: 'laptops', label: 'Laptops', item: 'laptop' },
  { key: 'tablets', label: 'Tablets', item: 'tablet' },
  { key: 'monitors', label: 'Monitors', item: 'monitor' },
  { key: 'cameras', label: 'Cameras', item: 'camera' },
  { key: 'electronics', label: 'Electronics', item: 'product' },
  { key: 'gaming', label: 'Gaming', item: 'product' },
  { key: 'furniture', label: 'Furniture', item: 'product' },
  { key: 'mattresses', label: 'Mattresses', item: 'mattress' },
]

const BY_KEY = Object.fromEntries(CATEGORIES.map((c) => [c.key, c]))

export const categoryLabel = (key) => BY_KEY[key]?.label ?? (key ? key[0].toUpperCase() + key.slice(1) : '')
export const categoryItem = (key) => BY_KEY[key]?.item ?? 'product'
