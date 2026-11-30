import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "우쿨렐레 연습곡 페이지",
  description: "우쿨렐레 연습곡과 코드 운지법을 기록하고, 곡 사진을 파일로 업로드할 수 있다. 곡 제목으로 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
