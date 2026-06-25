# Preparacion Entrevista Next.js + React

## 1. Estrategias de Renderizado en Next.js

Next.js ofrece varias formas de generar HTML. La clave de la entrevista es saber **cuando usar cada una** y **que problema resuelve**.

### Static Site Generation (SSG)

**Que es:** El HTML se genera **una sola vez** al momento de compilar (`next build`). Ese HTML estatico se sirve desde la CDN.

**Cuando usarlo:**

- Landing page de un producto
- Blog o documentacion (contenido que no cambia constantemente)
- Paginas legales (terminos, privacidad)

**Caso de uso real:**
Tienes un blog. Los articulos se escriben en Markdown. Al hacer `next build`, Next genera el HTML de cada post. Cuando un usuario entra, recibe HTML puro en milisegundos sin que tu servidor haga nada.

**En App Router:**

```tsx
// app/blog/[slug]/page.tsx
export async function generateStaticParams() {
	const posts = await getAllPosts(); // se ejecuta en build time
	return posts.map((post) => ({ slug: post.slug }));
}

export default async function Page({ params }) {
	const post = await getPost(params.slug);
	return <article>{post.content}</article>;
}
```

---

### Server-Side Rendering (SSR)

**Que es:** El HTML se genera **en cada request** en el servidor. El usuario siempre ve datos frescos.

**Cuando usarlo:**

- Dashboard con datos en tiempo real (ventas del dia, metricas)
- Paginas donde el contenido depende del usuario logueado
- SEO que necesita datos dinamicos que cambian cada minuto

**Caso de uso real:**
Un dashboard de administrador donde se muestran pedidos del dia. Si recargas la pagina a las 3:00 PM y a las 3:05 PM, debes ver pedidos distintos. No puedes cachear esto en build time.

**En App Router:**

```tsx
// app/dashboard/page.tsx
export const dynamic = 'force-dynamic'; // fuerza SSR

export default async function Dashboard() {
	const orders = await fetch('https://api.example.com/orders/today', {
		cache: 'no-store', // no guardar en cache
	}).then((r) => r.json());

	return (
		<div>
			<h1>Pedidos de hoy</h1>
			{orders.map((o) => (
				<OrderCard key={o.id} order={o} />
			))}
		</div>
	);
}
```

---

### Incremental Static Regeneration (ISR)

**Que es:** Es un hibrido. Generas HTML estatico en build time, pero Next lo **revalida en background** cada X segundos. El usuario siempre recibe respuesta rapida (estatico), pero los datos se actualizan solos.

**Cuando usarlo:**

- Listado de productos de e-commerce (precios/cambios no son criticos al segundo)
- Feed de noticias
- Paginas de categorias con muchos items

**Caso de uso real:**
Una tienda online con 10,000 productos. No quieres generar 10,000 paginas en cada deploy ni hacer SSR lento en cada visita. Con ISR:

1. El primer usuario que visita `/productos/123` dispara la generacion
2. Ese usuario espera un poco mas (se genera en el momento)
3. Los siguientes usuarios reciben la version cacheada instantaneamente
4. Pasados 60 segundos, el siguiente visitante recibe la version cacheada **pero en background se regenera** con datos frescos

**En App Router:**

```tsx
// app/products/[id]/page.tsx
export const revalidate = 60; // segundos

export default async function ProductPage({ params }) {
	const product = await fetch(`https://api.example.com/products/${params.id}`, {
		next: { revalidate: 60 },
	}).then((r) => r.json());

	return (
		<div>
			<h1>{product.name}</h1>
			<p>{product.price}</p>
		</div>
	);
}
```

**Pregunta tipica de entrevista:** "Que pasa si el producto cambia de precio?" -> El primer usuario despues de 60 segundos ve el precio viejo, pero en background Next actualiza la pagina. El siguiente usuario ya ve el nuevo precio.

---

### Client-Side Rendering (CSR)

**Que es:** El servidor manda un HTML casi vacio y JavaScript se encarga de construir la interfaz en el navegador.

**Cuando usarlo:**

- Interfaces muy interactivas (editores, canvas, dashboards con graficos en tiempo real)
- Contenido que solo se puede obtener desde el browser (geolocalizacion, WebSocket)
- Paginas detras de autenticacion donde el SEO no importa

**Caso de uso real:**
Un dashboard de trading donde los precios llegan por WebSocket cada segundo. No tiene sentido hacer SSR porque los datos cambian antes de que el HTML llegue al cliente. Mejor cargar la estructura y llenarla con datos desde el browser.

**En App Router:**

```tsx
'use client';

import { useEffect, useState } from 'react';

export default function LivePrices() {
	const [prices, setPrices] = useState([]);

	useEffect(() => {
		const ws = new WebSocket('wss://api.crypto.com/ws');
		ws.onmessage = (e) => setPrices(JSON.parse(e.data));
		return () => ws.close();
	}, []);

	return <PriceTable prices={prices} />;
}
```

---

## 2. Como se Construye y Monta una Pagina en Next.js

### Flujo con App Router (Next.js 13+)

```
1. El navegador hace una peticion a tu servidor
2. Next.js identifica que Server Components necesita renderizar
3. Los Server Components se ejecutan SOLO en el servidor -> generan HTML
4. El HTML viaja al navegador (el usuario ve contenido inmediatamente)
5. Junto con el HTML llega un "payload" de React (el arbol de componentes)
6. React "hidrata" los Client Components (les agrega interactividad: clicks, estado)
7. Navegaciones siguientes: Next pide solo los componentes que cambian (no recarga toda la pagina)
```

**Concepto clave: React Server Components (RSC)**

- Por defecto, TODOS los componentes en App Router son Server Components
- Se ejecutan solo en el servidor, nunca llegan al cliente como JavaScript
- Pueden acceder a bases de datos, archivos del sistema, variables de entorno privadas
- **No puedes usar hooks** (`useState`, `useEffect`) ni eventos (`onClick`)

**Cuando necesitas un Client Component:**

- Necesitas estado (`useState`)
- Necesitas efectos (`useEffect`)
- Necesitas eventos del browser (`onClick`, `onSubmit`)
- Necesitas APIs del browser (`window`, `localStorage`, `navigator`)

```tsx
// app/page.tsx — Server Component (default)
import { getProducts } from './lib/data';
import AddToCartButton from './AddToCartButton'; // Client Component

export default async function Page() {
	const products = await getProducts(); // esto corre en el servidor

	return (
		<div>
			{products.map((p) => (
				<div key={p.id}>
					<h2>{p.name}</h2>
					{/* Solo el boton es Client Component, el resto es HTML estatico */}
					<AddToCartButton productId={p.id} />
				</div>
			))}
		</div>
	);
}

// app/AddToCartButton.tsx — Client Component
('use client');

import { useState } from 'react';

export default function AddToCartButton({ productId }) {
	const [loading, setLoading] = useState(false);

	return (
		<button
			onClick={() => {
				setLoading(true);
				addToCart(productId);
			}}
			disabled={loading}
		>
			{loading ? 'Agregando...' : 'Agregar al carrito'}
		</button>
	);
}
```

**Ventaja:** El listado de productos llega como HTML puro (rapido, indexable por Google). Solo el boton de "Agregar al carrito" envia JavaScript al navegador. La pagina carga mucho mas rapido que si todo fuera CSR.

---

## 3. Data Fetching Sin useEffect

### El problema con useEffect

```tsx
'use client';

export default function Posts() {
	const [posts, setPosts] = useState([]);

	useEffect(() => {
		fetch('/api/posts')
			.then((r) => r.json())
			.then(setPosts);
	}, []);

	if (posts.length === 0) return <p>Cargando...</p>;
	return <PostList posts={posts} />;
}
```

**Problemas:**

1. El usuario ve una pantalla en blanco o "Cargando..." hasta que termina el fetch
2. No hay SEO: los crawlers ven "Cargando...", no los posts
3. Si hay multiples `useEffect`, se ejecutan en cascada (waterfall), haciendo todo mas lento
4. Race conditions: si el usuario navega rapido, el fetch viejo puede llegar despues

### La solucion: Server Components

```tsx
// app/posts/page.tsx — NO necesita 'use client'
async function getPosts() {
	const res = await fetch('https://api.example.com/posts', {
		next: { revalidate: 60 },
	});
	if (!res.ok) throw new Error('Failed to fetch');
	return res.json();
}

export default async function PostsPage() {
	const posts = await getPosts(); // se ejecuta en el servidor

	return (
		<main>
			<h1>Posts</h1>
			<ul>
				{posts.map((post) => (
					<li key={post.id}>{post.title}</li>
				))}
			</ul>
		</main>
	);
}
```

**Ventajas:**

- El usuario recibe HTML completo inmediatamente
- Google indexa el contenido sin problemas
- No hay JavaScript innecesario en el cliente
- El fetch ocurre en el servidor, mas cerca de la base de datos (menos latencia)

---

### Server Actions: Mutaciones sin API Routes

**Problema clasico:** Quieres crear un post. La forma antigua era:

1. Crear un formulario en React
2. En `onSubmit`, hacer `fetch('/api/posts', { method: 'POST' })`
3. Crear un archivo `pages/api/posts.ts` que maneje la peticion

**Con Server Actions:**

```tsx
// app/actions.ts
'use server';

import { revalidatePath } from 'next/cache';

export async function createPost(formData: FormData) {
	const title = formData.get('title');
	const content = formData.get('content');

	await db.post.create({
		data: { title, content },
	});

	revalidatePath('/posts'); // invalida el cache y regenera la pagina
}

// app/posts/new/page.tsx
import { createPost } from '../actions';

export default function NewPostPage() {
	return (
		<form action={createPost}>
			<input name='title' placeholder='Titulo' required />
			<textarea name='content' placeholder='Contenido' required />
			<button type='submit'>Crear Post</button>
		</form>
	);
}
```

**Ventajas:**

- No necesitas crear un endpoint REST (`/api/posts`)
- TypeScript tiene tipado end-to-end
- Menos codigo
- Puedes revalidar el cache inmediatamente despues de la mutacion

---

### Route Handlers (antes API Routes)

A veces si necesitas un endpoint REST (para integraciones externas, webhooks, mobile apps):

```tsx
// app/api/webhooks/stripe/route.ts
import { NextResponse } from 'next/server';

export async function POST(request: Request) {
	const payload = await request.json();
	const signature = request.headers.get('stripe-signature');

	// Verificar firma, procesar pago
	await processPayment(payload);

	return NextResponse.json({ received: true });
}
```

---

## 4. Trabajando Sin CMS / Backend Listo

### Situacion comun en entrevista:

"El backend aun no esta listo. Como sigues desarrollando el frontend sin bloquearte?"

### Estrategia 1: Capa de Mocks con Switch

```ts
// lib/data.ts
const USE_MOCKS = process.env.NEXT_PUBLIC_USE_MOCKS === 'true';

const mockPosts = [
	{ id: '1', title: 'Post de prueba', content: 'Lorem ipsum' },
	{ id: '2', title: 'Otro post', content: 'Contenido mock' },
];

export async function getPosts() {
	if (USE_MOCKS) {
		// Simula latencia de red
		await new Promise((r) => setTimeout(r, 500));
		return mockPosts;
	}

	const res = await fetch(`${process.env.API_URL}/posts`);
	return res.json();
}
```

**Flujo de trabajo:**

1. Tu y el backend acuerdan las interfaces TypeScript de la API
2. Implementas mocks que cumplan esas interfaces
3. Desarrollas toda la UI contra mocks
4. Cuando el backend este listo, cambias `USE_MOCKS=false` y todo funciona

### Estrategia 2: MSW (Mock Service Worker)

Intercepta peticiones HTTP reales en el navegador:

```bash
npm install msw --save-dev
```

```ts
// mocks/handlers.ts
import { http, HttpResponse } from 'msw';

export const handlers = [
	http.get('/api/posts', () => {
		return HttpResponse.json([{ id: '1', title: 'Mock Post' }]);
	}),
];
```

**Ventaja:** Tu codigo usa `fetch('/api/posts')` exactamente como lo hara en produccion. No hay logica de "si es mock haz esto, si no haz lo otro".

### Estrategia 3: JSON Server

Fake REST API en 30 segundos:

```bash
# db.json
{
  "posts": [
    { "id": 1, "title": "Post 1" },
    { "id": 2, "title": "Post 2" }
  ]
}

# Terminal
npx json-server --watch db.json --port 3001
```

Ahora tienes un API real en `http://localhost:3001/posts`.

---

## 5. Casos de Uso Practicos en Next.js

### Autenticacion con Middleware

**Caso:** Quieres proteger `/dashboard` y `/admin`. Si no hay token, redirigir a login.

```ts
// middleware.ts
import { NextResponse } from 'next/server';
import type { NextRequest } from 'next/server';

export function middleware(request: NextRequest) {
	const token = request.cookies.get('auth-token');

	if (!token) {
		return NextResponse.redirect(new URL('/login', request.url));
	}

	return NextResponse.next();
}

export const config = {
	matcher: ['/dashboard/:path*', '/admin/:path*'],
};
```

**Por que usar middleware:** Se ejecuta **antes** de que la pagina cargue. El usuario nunca ve un flash de contenido protegido.

---

### Optimizacion de Imagenes

**Caso:** Tu landing page tiene 10 imagenes de alta resolucion. Sin optimizacion, el usuario descarga 5MB de imagenes.

```tsx
import Image from 'next/image';

export default function Gallery() {
	return (
		<Image
			src='/hero.jpg'
			alt='Hero'
			width={1200}
			height={600}
			priority // carga inmediatamente (LCP optimization)
		/>
	);
}
```

**Que hace Next automaticamente:**

- Convierte a WebP/AVIF (formatos modernos, mas livianos)
- Genera multiples tamanos (responsive)
- Lazy loading (carga solo cuando entra al viewport)
- Evita layout shift (reserva espacio antes de cargar)

---

### Optimizacion de Fuentes

**Caso:** Usas Google Fonts. Sin optimizacion, hay un salto de layout cuando la fuente carga.

```tsx
import { Inter } from 'next/font/google';

const inter = Inter({
	subsets: ['latin'],
	display: 'swap', // muestra fuente fallback mientras carga
});

export default function RootLayout({ children }) {
	return (
		<html lang='es' className={inter.className}>
			<body>{children}</body>
		</html>
	);
}
```

**Que hace Next:** Descarga la fuente en build time, la self-hostea, y genera CSS con `font-display: swap`. Cero requests externos, cero layout shift.

---

### Fetching Paralelo (Evitar Waterfall)

**Caso:** Necesitas el usuario logueado Y sus posts. Si haces await uno tras otro, sumas latencias.

```tsx
// ❌ Mal: waterfall (uno tras otro)
export default async function Page() {
  const user = await getUser();     // 300ms
  const posts = await getPosts();   // + 300ms = 600ms total
  return ...;
}

// ✅ Bien: paralelo
export default async function Page() {
  const [user, posts] = await Promise.all([
    getUser(),   // 300ms
    getPosts()   // 300ms en paralelo
  ]);            // total ~300ms

  return (
    <div>
      <h1>Bienvenido {user.name}</h1>
      <PostList posts={posts} />
    </div>
  );
}
```

---

### Estados de Loading y Error

**Caso:** Quieres mostrar un skeleton mientras carga, y una pantalla de error si algo falla.

```tsx
// app/posts/page.tsx
import { getPosts } from './lib/data';
import { Suspense } from 'react';
import PostList from './PostList';
import PostSkeleton from './PostSkeleton';

export default function PostsPage() {
	return (
		<main>
			<h1>Posts</h1>
			<Suspense fallback={<PostSkeleton />}>
				<Posts />
			</Suspense>
		</main>
	);
}

async function Posts() {
	const posts = await getPosts();
	return <PostList posts={posts} />;
}
```

```tsx
// app/posts/error.tsx
'use client';

export default function Error({
	error,
	reset,
}: {
	error: Error;
	reset: () => void;
}) {
	return (
		<div>
			<h2>Algo salio mal</h2>
			<p>{error.message}</p>
			<button onClick={reset}>Intentar de nuevo</button>
		</div>
	);
}
```

---

## 6. Conceptos Clave de React para la Entrevista

### Virtual DOM

React mantiene una copia del DOM en memoria (arbol de objetos JavaScript). Cuando cambia el estado, React compara el arbol nuevo con el viejo (diffing), calcula los cambios minimos, y actualiza solo esos nodos en el DOM real. Es mas eficiente que manipular el DOM directamente.

### Reglas de los Hooks

- Solo llamar hooks en el nivel superior de componentes (no dentro de if/for)
- Solo llamar hooks en componentes de React o custom hooks
- Los hooks deben empezar con `use`

### useMemo y useCallback

```tsx
// useMemo: cachea el resultado de una computacion
const expensiveValue = useMemo(() => {
	return data.filter((x) => x.active).sort((a, b) => b.score - a.score);
}, [data]);

// useCallback: cachea la definicion de una funcion
const handleSubmit = useCallback((values) => {
	api.submit(values);
}, []);
```

**Cuando usarlos:**

- `useMemo`: cuando tienes calculos costosos
- `useCallback`: cuando pasas funciones a componentes hijos que estan memoizados (evita re-renders innecesarios)

**Cuando NO usarlos:** No los uses por defecto. React ya es rapido. Usalos solo cuando hayas identificado un problema de performance.

### Ref vs State

```tsx
const [count, setCount] = useState(0); // cambiar esto re-renderiza el componente
const inputRef = useRef(null); // cambiar esto NO re-renderiza

// Ref es util para:
// - Referencias a elementos DOM
// - Valores que necesitas persistir entre renders sin causar re-render
// - Intervalos/timeout IDs
```

### Context

```tsx
// Evita prop drilling (pasar props por 5 niveles de componentes)
const ThemeContext = createContext('light');

function App() {
	return (
		<ThemeContext.Provider value='dark'>
			<Toolbar />
		</ThemeContext.Provider>
	);
}

// Cualquier componente hijo puede acceder al tema sin recibir props
function Button() {
	const theme = useContext(ThemeContext);
	return <button className={theme}>Click</button>;
}
```

**Limitacion de Context:** Cuando el valor cambia, TODOS los consumidores se re-renderizan. No es un state manager (no tiene selectores). Para apps grandes usa Zustand, Redux Toolkit o Jotai.

---

## 7. Tabla Comparativa Rapida

| Estrategia        | Cuando Usar                       | Freshness de Datos     | JS al Cliente   |
| ----------------- | --------------------------------- | ---------------------- | --------------- |
| **SSG**           | Landing, blog, docs               | Build time             | Minimo          |
| **SSR**           | Dashboards, auth, SEO dinamico    | Cada request           | Minimo          |
| **ISR**           | E-commerce, listados grandes      | Stale-while-revalidate | Minimo          |
| **CSR**           | Apps muy interactivas, WebSockets | Tiempo real            | Bundle completo |
| **Server Action** | Formularios, mutaciones           | N/A                    | Sin API route   |

---

## 8. Preguntas Probables en la Entrevista

### "Como manejas el SEO en Next.js?"

**Respuesta:** Con el Metadata API. En Server Components puedes exportar `metadata` o usar `generateMetadata()` para meta tags dinamicos. SSR garantiza que Google vea el contenido completo.

```tsx
export async function generateMetadata({ params }) {
	const post = await getPost(params.slug);
	return {
		title: post.title,
		description: post.excerpt,
		openGraph: { images: [post.coverImage] },
	};
}
```

### "Diferencia entre Pages Router y App Router?"

**Respuesta:**

- **Pages Router:** Todo es CSR o SSR por pagina. `_app.tsx` envuelve todo. API routes en `pages/api`.
- **App Router:** Server Components por defecto. Layouts anidados (`layout.tsx`). Streaming (enviar HTML en chunks). Server Actions. Colocation de codigo.

### "Como evitas el prop drilling?"

**Respuesta:**

1. **Composicion:** Pasar children en lugar de props
2. **Context:** Para datos que muchos componentes necesitan (tema, auth)
3. **Server Components:** Colocar el data fetching cerca de donde se usa

### "Por que no hacer fetch en useEffect?"

**Respuesta:**

1. **Waterfall:** Los componentes hijos esperan a que el padre termine para empezar sus propios fetches
2. **No SSR:** El servidor no espera el fetch, el usuario ve "Cargando..."
3. **Race conditions:** Navegaciones rapidas pueden dejar fetchs viejos activos
4. **SEO:** Los crawlers no ven el contenido

La solucion: Server Components con `async/await` directamente.

### "Que es la hidratacion (hydration)?"

**Respuesta:** Es el proceso donde React toma el HTML estatico generado en el servidor y le "engancha" los event listeners y el estado. Antes de la hidratacion, los botones no hacen nada al clickearlos. Por eso es importante que el HTML del servidor coincida exactamente con lo que React renderizaria en el cliente (mismatch errors).

### "Como manejas errores en produccion?"

**Respuesta:**

- `error.tsx` para errores de renderizado en rutas
- `global-error.tsx` para errores a nivel de layout raiz
- Loguear en servicio externo (Sentry, LogRocket)
- `not-found.tsx` para 404s
- Retry con backoff para errores transitorios

---

## 9. Seguridad en Next.js

### 1. Proteccion de Rutas con Middleware

**Que es:** Es como un portero en la puerta de un edificio. Antes de que alguien entre a una pagina, Next revisa si tiene permiso.

**Caso de uso real:**
Tienes un dashboard de admin en `/dashboard` y una pagina de login en `/login`. Si un usuario sin sesion intenta entrar a `/dashboard`, el middleware lo detecta y lo manda a `/login` ANTES de que la pagina cargue. Al reves, si ya esta logueado e intenta ir a `/login`, lo manda al dashboard.

**Regla de oro:** El middleware es rapido pero no es infalible. Tambien debes validar la sesion dentro de Server Components y Server Actions, porque un usuario avanzado podria llamar directamente una accion sin pasar por la interfaz.

---

### 2. Autenticacion: Quien eres?

**Que es:** Verificar la identidad del usuario. En Next.js esto se maneja con librerias como Auth.js (antes NextAuth).

**Caso de uso real:**
Una plataforma de cursos online. Los usuarios pueden registrarse con email/contrasena o con Google. Auth.js maneja todo el flujo OAuth (redirigir a Google, recibir el token, crear la sesion) y tu solo configuras los proveedores. La sesion se guarda en una cookie HTTP-only (el navegador la envia automaticamente, pero JavaScript no puede leerla, lo que protege contra XSS).

**Concepto clave: HTTP-only cookies**
Son cookies que el navegador envia en cada request pero JavaScript del lado del cliente NO puede acceder a ellas. Esto evita que un atacante que inyecte codigo malicioso robe tu token de sesion.

---

### 3. Autorizacion: Que puedes hacer?

**Diferencia con autenticacion:** Autenticacion es "eres quien dices ser". Autorizacion es "tienes permiso para hacer esto".

**Caso de uso real:**
En el mismo dashboard de admin, hay usuarios normales y admins. Ambos estan autenticados, pero solo los admins pueden ver `/admin/usuarios` y ejecutar la accion de eliminar un usuario. Debes validar el rol en el middleware, en la pagina y en la Server Action.

**Regla:** Nunca confies en que la UI oculte un boton. Si un usuario normal descubre el endpoint de eliminar usuarios y lo llama, tu backend debe rechazarlo.

---

### 4. Server Actions: Validar Siempre

**Que son:** Funciones que se ejecutan en el servidor pero se llaman desde el cliente (por ejemplo, al enviar un formulario).

**Caso de uso real:**
Un formulario de contacto que guarda en base de datos. Un usuario malicioso podria abrir DevTools y llamar a tu Server Action directamente con un script. Si no validas los datos, podrian insertar SQL, HTML malicioso o campos que no existian en el formulario.

**Solucion:** Siempre valida que el usuario este autenticado, que tenga permisos y que los datos sean del tipo y formato correcto antes de guardar nada.

---

### 5. Variables de Entorno: Que expones al cliente?

**Regla simple:** Todo lo que empiece con `NEXT_PUBLIC_` llega al navegador del usuario. Todo lo demas se queda solo en el servidor.

**Caso de uso real:**
Tienes una API key de Stripe. Si la pones como `NEXT_PUBLIC_STRIPE_KEY`, cualquier usuario que abra DevTools la vera y podria usarla. La key publica de Stripe SI puede ser `NEXT_PUBLIC_`, pero la SECRETA nunca. Las keys de servicios externos (AWS, bases de datos) nunca deben ser publicas.

---

### 6. Sanitizacion de Inputs

**Que es:** Limpiar lo que el usuario escribe antes de guardarlo o mostrarlo.

**Caso de uso real:**
Un blog con comentarios. Un usuario escribe `<script>alert('hackeado')</script>` en un comentario. Si lo guardas y luego lo muestras tal cual en la pagina, ese script se ejecutara en el navegador de quien lo vea (XSS).

**Solucion:** Nunca renderices HTML directamente desde input del usuario. Next.js por defecto escapa contenido (no ejecuta scripts), pero si usas `dangerouslySetInnerHTML` o generas markdown a HTML, debes sanitizar primero.

---

### 7. Headers de Seguridad

**Que son:** Directivas que el servidor envia al navegador para restringir que puede hacer la pagina.

**Caso de uso real:**
Tu sitio no necesita acceder a la camara del usuario ni abrir ventanas emergentes. Con headers de seguridad le dices al navegador: "No permitas que esta pagina sea embebida en un iframe de otro dominio" (evita clickjacking), "No ejecutes scripts que vengan de dominios que no conozco" (politica de contenido), etc.

---

### 8. Rate Limiting

**Que es:** Limitar cuantas peticiones puede hacer un usuario en un periodo de tiempo.

**Caso de uso real:**
Un endpoint de login. Sin rate limiting, un atacante puede usar un script para probar miles de contrasenas en minutos (ataque de fuerza bruta). Limitando a 5 intentos por minuto, haces este ataque impracticable.

---

## 10. Resumen para la Entrevista

**Pregunta:** "Como gestionas la seguridad en Next.js?"

**Respuesta estructurada:**

1. **Middleware** para proteger rutas antes de que carguen
2. **Auth.js** para autenticacion con cookies HTTP-only
3. **Validar en Server Actions** (nunca confiar en la UI)
4. **Autorizacion por roles** en paginas y acciones
5. **Variables de entorno** correctas (nunca exponer secretos con `NEXT_PUBLIC`)
6. **Sanitizar inputs** antes de guardar o mostrar
7. **Headers de seguridad** y rate limiting en endpoints sensibles
