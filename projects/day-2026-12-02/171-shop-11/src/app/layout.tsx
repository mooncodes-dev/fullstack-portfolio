import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "스페셜티 커피 원두 상점",
  description: "커피 원두 상품과 로스팅 정보를 소개하고, 원두 사진을 파일로 업로드할 수 있다. 방문자가 상품에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
