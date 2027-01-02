// スリット盤の材料の配り口（ページから・人間確認の関門を通る）。中身は edge/slitban.mjs
import { onSlitbanGet } from "../../edge/slitban.mjs";
export const onRequest = (context) => onSlitbanGet(context);
