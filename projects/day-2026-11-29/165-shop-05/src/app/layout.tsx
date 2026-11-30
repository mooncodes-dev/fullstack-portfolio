import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "수제 김치 상점",
  description: "직접 담근 김치와 절임 반찬을 판매하고, 상품 사진을 파일로 업로드할 수 있다. 상품 이름으로 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
