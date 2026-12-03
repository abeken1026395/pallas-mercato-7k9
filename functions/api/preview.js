// 直前情報をリポジトリを通さずに配る試し（実験場）。中身は edge/livePreview.mjs
import { onLivePreview } from "../../edge/livePreview.mjs";
export const onRequest = (context) => onLivePreview(context);
