import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "공연 의상 디자이너 포트폴리오",
  description: "무대 의상과 캐릭터 디자인을 보여주고, 의상 사진을 파일로 업로드할 수 있다. 방문자가 의상에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
