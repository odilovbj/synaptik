/** Where am I, and how do I get back. */
export const Crumbs = ({ at, here }: { at: [string, string][]; here: string }) => <nav className="crumbs" aria-label="You are here"><ol>{at.map(([r, n]) => <li key={r}><a href={'#' + r}>{n}</a></li>)}<li aria-current="page">{here}</li></ol></nav>;
