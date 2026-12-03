import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "수집가 모임 포럼",
  description: "수집품 자랑과 교환 정보를 나누고, 수집품 사진을 파일로 업로드할 수 있다. 방문자가 글에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
