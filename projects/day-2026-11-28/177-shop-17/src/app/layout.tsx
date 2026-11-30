import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "수제 액세서리 상점",
  description: "만든 액세서리와 주얼리를 판매하고, 사진을 파일로 업로드할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
