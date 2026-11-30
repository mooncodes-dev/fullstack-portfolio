import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "단호박 요리 레시피 사이트",
  description: "단호박으로 만드는 요리와 간식을 소개하고, 요리 이름으로 검색할 수 있다. 방문자가 레시피에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
