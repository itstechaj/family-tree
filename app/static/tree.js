const tree = document.querySelector("#treeViewport");
const treeBody = document.querySelector("#treeCanvas");

if (tree && treeBody) {
  let zoom = 1;

  const render = () => {
    tree.style.setProperty("--tree-zoom", zoom.toString());
    tree.querySelectorAll(".tree-node").forEach((node) => {
      node.style.transform = `scale(${zoom})`;
      node.style.transformOrigin = "center";
      node.style.margin = `${Math.max(0, (zoom - 1) * 24)}px`;
    });
  };

  document.querySelector("[data-zoom='in']")?.addEventListener("click", () => {
    zoom = Math.min(1.3, zoom + 0.1);
    render();
  });

  document.querySelector("[data-zoom='out']")?.addEventListener("click", () => {
    zoom = Math.max(0.75, zoom - 0.1);
    render();
  });

  document.querySelector("[data-reset]")?.addEventListener("click", () => {
    zoom = 1;
    render();
  });
}
