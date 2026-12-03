import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "폰트 디자인 포트폴리오",
  description: "디자인한 폰트와 서체를 올리고, 폰트 사진을 파일로 업로드할 수 있다. 방문자가 폰트에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
