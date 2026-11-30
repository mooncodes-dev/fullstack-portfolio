import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 홈오피스 꾸미기 블로그",
  description: "집 사무실 꾸미기와 책상 배치를 기록하고, 사진을 파일로 업로드할 수 있다. 용품 이름으로 글을 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
