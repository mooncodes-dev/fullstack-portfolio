import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "피크닉 샌드위치 레시피 사이트",
  description: "소풍에 어울리는 샌드위치를 모으고, 방문자가 레시피에 댓글을 남길 수 있다. 샌드위치에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
