import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "문구 소품 상점",
  description: "직접 디자인한 문구와 스티커를 판매하고, 상품 이름으로 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
