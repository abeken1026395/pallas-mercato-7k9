// スリット盤の材料の受け口（作り手から・署名つき）。中身は edge/slitban.mjs
import { onSlitbanPost } from "../../edge/slitban.mjs";
export const onRequest = (context) => onSlitbanPost(context);
