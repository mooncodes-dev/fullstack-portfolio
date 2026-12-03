import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "주말 브런치 레시피 사이트",
  description: "주말 브런치 메뉴 레시피를 공유하고, 메뉴 이름으로 레시피를 검색할 수 있다. 방문자가 레시피에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
