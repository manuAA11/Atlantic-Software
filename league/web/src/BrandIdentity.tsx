import {brand} from './brand.mjs';
export function Brand(){return <img className="brand-logo" src={brand.logo} alt={brand.name} width="298" height="50"/>;}
export function BrandFooter(){return <p className="copyright">{brand.footer}</p>;}
