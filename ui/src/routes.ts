/** Addresses of the app's pages, shared by the routes and the navigation menu. */

/** The address of the factory building a product: one factory per product, under /factories. */
export function factoryPath(productSlug: string): string {
  return `/factories/${productSlug}`
}
