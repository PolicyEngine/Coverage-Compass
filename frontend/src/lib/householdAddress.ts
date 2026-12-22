/**
 * The household goes after the # in the address. Browsers never send that part
 * to a server or to the next page. Google Analytics records the ? part, where
 * older links keep the household. It leaves the # part out of most of what it
 * sends, but on some page loads it sends the whole address when someone comes
 * Back to the page.
 */

/**
 * Give this to every form as its action. Analytics also records where a form
 * goes, and a form with no action goes to the full address, # part included.
 */
export const FORM_ACTION = process.env.NEXT_PUBLIC_BASE_PATH || '/';

/**
 * Move an older link's household after the #. Campaign tags stay, because
 * Analytics needs them, and so does the flag set by pages that embed this app.
 * The page runs this as an inline script before Analytics loads, so it can't
 * use anything outside itself.
 */
export function moveHouseholdOutOfQuery(): void {
  const { search, pathname, hash } = window.location;
  const kept = new URLSearchParams();
  const household = new URLSearchParams();
  new URLSearchParams(search).forEach((value, key) => {
    const stays = /^(embedded|utm_\w+|gclid|gbraid|wbraid|dclid|fbclid|_gl)$/.test(key);
    (stays ? kept : household).append(key, value);
  });
  if (!household.toString()) return;
  // A newer link already has its household after the #. Anything else in the
  // query, such as a newsletter's own tag, must not replace it.
  const moved = new URLSearchParams(hash.slice(1)).has('s') ? hash : `#${household}`;
  const query = kept.toString();
  // Analytics can wrap history.replaceState, which would show it the old address.
  window.History.prototype.replaceState.call(
    window.history,
    window.history.state,
    '',
    `${pathname}${query && `?${query}`}${moved}`,
  );
}

/** The household in the address, if there is one. */
export const householdParams = () => window.location.hash.slice(1);

/** Put a household in the address, or take it out if there is none to share. */
export function setHouseholdParams(params: string): void {
  const { pathname, search } = window.location;
  window.history.replaceState(null, '', `${pathname}${search}${params && `#${params}`}`);
}

/**
 * Load the household when a link to one opens in the same tab. Only the part
 * after the # changes then, so the browser doesn't load the page again itself.
 */
export function reloadOnHouseholdLink(): () => void {
  const reload = () => {
    if (!new URLSearchParams(householdParams()).has('s')) return;
    window.scrollTo(0, 0);
    window.location.reload();
  };
  window.addEventListener('hashchange', reload);
  return () => window.removeEventListener('hashchange', reload);
}
