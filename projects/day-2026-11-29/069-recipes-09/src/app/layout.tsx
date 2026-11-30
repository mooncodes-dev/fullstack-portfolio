import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "고구마 간식 레시피 사이트",
  description: "고구마로 만드는 간식을 소개하고, 간식을 추가·수정·삭제할 수 있다. 방문자가 레시피에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
