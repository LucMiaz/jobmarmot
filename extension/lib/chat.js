/**
 * Putting a text into the chat of an AI.
 *
 * The application notes which text belongs there (jobmarmot/chatbots.py) and opens the page. The
 * extension puts it in when the user clicks its button on that page, and says which files to
 * add. It adds no file and never sends the message.
 *
 * No site is named here. The message field is found by what it is, so that an address added by
 * the user works as well.
 */

/** Whether two addresses belong to the same site, such as www.example.org and chat.example.org. */
export function sameSite(a, b) {
  try {
    const site = (url) => {
      const { protocol, hostname } = new URL(url);
      if (!/^https?:$/.test(protocol)) throw new Error("no web page");
      // Numbers are no names: 10.0.0.1 and 7.7.0.1 have nothing in common.
      return /^[\d.]+$/.test(hostname) ? hostname : hostname.split(".").slice(-2).join(".");
    };
    return site(a) === site(b);
  } catch {
    return false;
  }
}

/**
 * Put a text into the chat of the page.
 *
 * Runs inside the page (scripting.executeScript, world "MAIN"), so it may use nothing from
 * outside itself. In the world of the extension, Firefox would not let the page read what is
 * pasted.
 *
 * @param {string} text The message.
 * @returns {boolean} Whether it is there; false without a message field.
 */
export function fillChat(text) {
  const visible = (e) => {
    const box = e.getBoundingClientRect();
    return box.width > 40 && box.height > 8 && getComputedStyle(e).visibility === "visible";
  };
  const editors = [...document.querySelectorAll(
    'textarea, [contenteditable="true"], [contenteditable="plaintext-only"], [contenteditable=""]',
  )].filter((e) => visible(e) && !e.disabled && !e.readOnly);
  // The field for a new message is the lowest one; an earlier message can be a field too.
  const bottom = (e) => e.getBoundingClientRect().bottom;
  const editor = editors.sort((a, b) => bottom(b) - bottom(a))[0];
  if (!editor) return false;
  editor.focus();

  const isField = editor instanceof HTMLTextAreaElement;
  const start = text.trim().split("\n")[0].slice(0, 60);
  const holds = () => (isField ? editor.value : editor.innerText).includes(start);
  if (holds()) return true; // the user clicked twice
  if (isField) {
    // Frameworks replace the setter of the element, to notice what the user types.
    const { set } = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value");
    set.call(editor, [editor.value.trim(), text].filter(Boolean).join("\n\n"));
    editor.dispatchEvent(new Event("input", { bubbles: true }));
    return holds();
  }
  const selection = getSelection();
  selection.selectAllChildren(editor);
  selection.collapseToEnd();
  // Paste as the user would, which keeps the lines apart.
  const data = new DataTransfer();
  data.setData("text/plain", text);
  const event = new ClipboardEvent("paste",
    { clipboardData: data, bubbles: true, cancelable: true, composed: true });
  // Not every browser takes the data from the constructor.
  if (event.clipboardData !== data) Object.defineProperty(event, "clipboardData", { value: data });
  // A chat may turn a long text into an attachment. It has taken it all the same.
  return !editor.dispatchEvent(event) || document.execCommand("insertText", false, text);
}
