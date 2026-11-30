import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "피자 레시피 사이트",
  description: "집에서 만드는 피자 레시피와 토핑 조합을 공유하고, 토핑으로 레시피를 검색할 수 있다. 방문자가 레시피에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
