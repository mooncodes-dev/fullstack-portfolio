import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "어린이 그림책 상점",
  description: "직접 만든 그림책과 동화책을 판매하고, 상품 이름으로 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
